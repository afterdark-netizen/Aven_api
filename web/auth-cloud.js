(() => {
  const $ = id => document.getElementById(id);
  const modal = $('authModal');
  const form = $('authForm');
  if (!modal || !form) return;
  let mode = 'login';
  let token = sessionStorage.getItem('aven_access_token') || '';
  let user = null;

  function apiBase() {
    return (localStorage.getItem('aven_api_base') || 'https://aven-api-production-90e09858.up.railway.app').replace(/\\/$/, '');
  }
  function showFeedback(message, error = false) {
    const el = $('authFeedback');
    el.textContent = message;
    el.style.color = error ? '#ff9a9a' : '#b9a4e8';
  }
  function setMode(next) {
    mode = next;
    $('authTitle').textContent = mode === 'login' ? 'Welcome to AVEN' : 'Create your AVEN account';
    $('authDescription').textContent = mode === 'login' ? 'Sign in to access your account and cloud conversations.' : 'Create an account to keep your conversations synced to the cloud.';
    $('authSubmit').textContent = mode === 'login' ? 'Sign in' : 'Create account';
    $('authMode').textContent = mode === 'login' ? 'Create account' : 'I already have an account';
    $('authPassword').autocomplete = mode === 'login' ? 'current-password' : 'new-password';
    showFeedback('');
  }
  function updateButton() {
    const button = $('authOpen');
    if (!button) return;
    button.textContent = token && user ? 'Sign out' : 'Sign in';
    const profile = document.querySelector('.profile strong');
    if (profile) profile.textContent = user?.email || 'Your workspace';
    const small = document.querySelector('.profile small');
    if (small) small.textContent = token ? 'Cloud account' : 'Personal edition';
  }
  function open() {
    setMode('login');
    modal.classList.add('open');
    loadGoogleButton();
  }
  let googleInitialized = false;
  async function loadGoogleButton() {
    const host = $('googleSignIn');
    if (!host || googleInitialized) return;
    try {
      const response = await fetch(apiBase() + '/v1/auth/google/config');
      const config = await response.json();
      if (!response.ok || !config.enabled || !config.client_id) {
        host.textContent = 'Google sign-in setup pending';
        return;
      }
      const render = () => {
        if (!window.google?.accounts?.id) return;
        window.google.accounts.id.initialize({
          client_id: config.client_id,
          callback: async result => {
            try {
              const login = await fetch(apiBase() + '/v1/auth/google', {
                method:'POST', headers:{'Content-Type':'application/json'},
                body:JSON.stringify({credential:result.credential})
              });
              const data = await login.json().catch(() => ({}));
              if (!login.ok) throw new Error(data.detail?.message || 'Google sign-in failed.');
              token = data.access_token; user = data.user;
              sessionStorage.setItem('aven_access_token', token);
              sessionStorage.setItem('aven_user', JSON.stringify(user));
              updateButton(); modal.classList.remove('open');
              document.dispatchEvent(new CustomEvent('aven:authenticated', {detail:{user}}));
            } catch (error) { showFeedback(error.message || 'Google sign-in failed.', true); }
          }
        });
        host.replaceChildren();
        window.google.accounts.id.renderButton(host, {theme:'outline',size:'large',shape:'pill',text:'continue_with',width:280});
        googleInitialized = true;
      };
      if (window.google?.accounts?.id) render();
      else {
        const script = document.createElement('script');
        script.src = 'https://accounts.google.com/gsi/client';
        script.async = true; script.defer = true; script.onload = render;
        script.onerror = () => { host.textContent = 'Google sign-in could not load.'; };
        document.head.append(script);
      }
    } catch (_) { host.textContent = 'Google sign-in is temporarily unavailable.'; }
  }
  $('authOpen')?.addEventListener('click', () => {
    if (token) {
      token = ''; user = null;
      sessionStorage.removeItem('aven_access_token');
      sessionStorage.removeItem('aven_user');
      updateButton();
      showFeedback('Signed out.');
      return;
    }
    open();
  });
  $('authCancel')?.addEventListener('click', () => modal.classList.remove('open'));
  modal.addEventListener('click', event => { if (event.target === modal) modal.classList.remove('open'); });
  $('authMode')?.addEventListener('click', () => setMode(mode === 'login' ? 'register' : 'login'));
  form.addEventListener('submit', async event => {
    event.preventDefault();
    const email = $('authEmail').value.trim();
    const password = $('authPassword').value;
    $('authSubmit').disabled = true;
    showFeedback(mode === 'login' ? 'Signing in…' : 'Creating your account…');
    try {
      const response = await fetch(apiBase() + '/v1/auth/' + mode, {
        method: 'POST',
        headers: {'Content-Type':'application/json'},
        body: JSON.stringify({email, password})
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) {
        const detail = data.detail;
        throw new Error((detail && detail.message) || (typeof detail === 'string' ? detail : 'Account request failed (' + response.status + ').'));
      }
      token = data.access_token;
      user = data.user;
      sessionStorage.setItem('aven_access_token', token);
      sessionStorage.setItem('aven_user', JSON.stringify(user));
      updateButton();
      modal.classList.remove('open');
      document.dispatchEvent(new CustomEvent('aven:authenticated', {detail:{user}}));
    } catch (error) {
      showFeedback(error.message || 'Could not connect to AVEN accounts.', true);
    } finally {
      $('authSubmit').disabled = false;
    }
  });
  try { user = JSON.parse(sessionStorage.getItem('aven_user') || 'null'); } catch (_) { user = null; }
  updateButton();
  window.AVENAuth = {
    get token() { return token; },
    get user() { return user; },
    apiFetch(path, options = {}) {
      return fetch(apiBase() + path, {
        ...options,
        headers: {...(options.headers || {}), Authorization: 'Bearer ' + token}
      });
    },
    async ensureConversation(chat, firstMessage) {
      if (chat.cloudId) return chat.cloudId;
      const response = await this.apiFetch('/v1/conversations', {
        method:'POST', headers:{'Content-Type':'application/json'},
        body:JSON.stringify({title:firstMessage.slice(0,157) || 'New conversation'})
      });
      if (!response.ok) throw new Error('Could not create cloud conversation.');
      const payload = await response.json();
      chat.cloudId = payload.data.id;
      return chat.cloudId;
    },
    async saveMessage(chat, role, content) {
      if (!chat.cloudId) return;
      const response = await this.apiFetch('/v1/conversations/' + encodeURIComponent(chat.cloudId) + '/messages', {
        method:'POST', headers:{'Content-Type':'application/json'},
        body:JSON.stringify({role,content})
      });
      if (!response.ok) throw new Error('Could not sync conversation message.');
    },
    async refreshConversations() {
      const response = await this.apiFetch('/v1/conversations');
      if (!response.ok) throw new Error('Could not load cloud conversations.');
      const payload = await response.json();
      window.AVENApp?.mergeCloudConversations(payload.data || []);
    }
  };
  document.addEventListener('aven:authenticated', () => {
    window.AVENAuth.refreshConversations().catch(error => showFeedback(error.message, true));
  });
  if (token) window.AVENAuth.refreshConversations().catch(() => {});
})();