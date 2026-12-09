(() => {
  'use strict';
  const STORAGE_KEY = 'aven_voice_preferences_v1';
  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  const state = {
    enabled: true,
    autoSpeak: false,
    gender: 'female',
    voiceURI: '',
    rate: 1,
    pitch: 1,
    recognition: null,
    voices: []
  };
  try {
    const saved = JSON.parse(localStorage.getItem(STORAGE_KEY) || '{}');
    Object.assign(state, {
      autoSpeak: saved.autoSpeak === true,
      gender: saved.gender === 'male' ? 'male' : 'female',
      voiceURI: typeof saved.voiceURI === 'string' ? saved.voiceURI : '',
      rate: Number.isFinite(saved.rate) ? Math.min(1.5, Math.max(0.7, saved.rate)) : 1,
      pitch: Number.isFinite(saved.pitch) ? Math.min(1.3, Math.max(0.8, saved.pitch)) : 1
    });
  } catch (_) {}

  const style = document.createElement('style');
  style.textContent = `
    .aven-voice-actions{display:flex;gap:7px;align-items:center}
    .aven-voice-btn{border:1px solid #3b334c;background:#1b1428;color:#e7d8ff;border-radius:9px;padding:8px 10px;font-size:11px;font-weight:750}
    .aven-voice-btn.active{background:#34214a;border-color:#9c70d0}
    .aven-voice-btn:disabled{opacity:.5}
    .aven-voice-modal{position:fixed;inset:0;z-index:20;background:#02040bdc;display:none;align-items:center;justify-content:center;padding:16px}
    .aven-voice-modal.open{display:flex}
    .aven-voice-panel{width:min(520px,100%);max-height:90dvh;overflow:auto;background:#111720;border:1px solid #49375e;border-radius:18px;padding:20px;box-shadow:0 24px 90px #000b}
    .aven-voice-head{display:flex;justify-content:space-between;gap:12px;align-items:flex-start}
    .aven-voice-kicker{font-size:10px;letter-spacing:.2em;color:#bd91ff;font-weight:800}
    .aven-voice-panel h2{margin:5px 0 5px;font-size:23px}
    .aven-voice-sub{margin:0 0 18px;color:#929daf;font-size:12px}
    .aven-voice-close{border:1px solid #343e4d;background:#171e29;color:#e8edf5;border-radius:9px;width:34px;height:34px}
    .aven-voice-field{margin:14px 0}
    .aven-voice-field label{display:block;font-size:11px;color:#c0c9d7;margin-bottom:7px}
    .aven-voice-field select{width:100%;padding:11px;border:1px solid #343e4d;background:#090d13;color:#f2f5fa;border-radius:10px}
    .aven-voice-genders{display:grid;grid-template-columns:1fr 1fr;gap:8px}
    .aven-voice-genders button{border:1px solid #343e4d;background:#151b25;color:#b9c2d0;padding:11px;border-radius:10px;font-weight:750}
    .aven-voice-genders button.selected{border-color:#9b70ce;background:#261a36;color:#f0e4ff}
    .aven-voice-range{width:100%;accent-color:#ad78ff}
    .aven-voice-check{display:flex;align-items:center;gap:9px;color:#c5cedb;font-size:12px}
    .aven-voice-check input{accent-color:#ad78ff}
    .aven-voice-note{border:1px solid #343e4d;background:#0c1119;border-radius:10px;padding:11px;color:#8f9bad;font-size:10px;line-height:1.55}
    .aven-voice-footer{display:flex;justify-content:flex-end;gap:8px;margin-top:17px}
    .aven-voice-footer button{border:0;border-radius:9px;padding:10px 14px;font-weight:800}
    .aven-voice-preview{background:#ad78ff;color:#140d20}
    .aven-voice-done{background:#252d39;color:#e9edf4}
    .aven-voice-status{font-size:10px;color:#bda1e8;min-height:16px;margin-top:8px}
    @media(max-width:420px){.aven-voice-panel{padding:16px}.aven-voice-actions{gap:5px}.aven-voice-btn{padding:8px;font-size:10px}}
  `;
  document.head.append(style);

  const modal = document.createElement('div');
  modal.className = 'aven-voice-modal';
  modal.id = 'avenVoiceModal';
  modal.innerHTML = `
    <section class="aven-voice-panel" role="dialog" aria-modal="true" aria-labelledby="avenVoiceTitle">
      <div class="aven-voice-head"><div><div class="aven-voice-kicker">AVEN AUDIO EXPERIENCE</div><h2 id="avenVoiceTitle">Voice Studio</h2><p class="aven-voice-sub">Choose how AVEN sounds and how you speak to it.</p></div><button class="aven-voice-close" id="avenVoiceClose" type="button" aria-label="Close">✕</button></div>
      <div class="aven-voice-field"><label>Voice style</label><div class="aven-voice-genders"><button type="button" data-gender="female">♀ Female</button><button type="button" data-gender="male">♂ Male</button></div></div>
      <div class="aven-voice-field"><label for="avenVoiceSelect">Available voice on this device</label><select id="avenVoiceSelect"></select></div>
      <div class="aven-voice-field"><label for="avenVoiceRate">Speaking speed: <span id="avenVoiceRateValue">1.0×</span></label><input class="aven-voice-range" id="avenVoiceRate" type="range" min="0.7" max="1.5" step="0.1" value="1"></div>
      <div class="aven-voice-field"><label for="avenVoicePitch">Voice pitch: <span id="avenVoicePitchValue">1.0</span></label><input class="aven-voice-range" id="avenVoicePitch" type="range" min="0.8" max="1.3" step="0.1" value="1"></div>
      <div class="aven-voice-field"><label class="aven-voice-check"><input id="avenAutoSpeak" type="checkbox"> Automatically speak AVEN's replies</label></div>
      <div class="aven-voice-note">Voice choices come from your device or browser. Availability, accent and gender labels vary by device. These are not yet custom AVEN-generated voices. Microphone access requires browser permission and a supported speech-recognition service.</div>
      <div class="aven-voice-status" id="avenVoiceStatus" role="status"></div>
      <div class="aven-voice-footer"><button class="aven-voice-done" id="avenVoiceDone" type="button">Save preferences</button><button class="aven-voice-preview" id="avenVoicePreview" type="button">Preview voice ▶</button></div>
    </section>`;
  document.body.append(modal);

  const $ = id => document.getElementById(id);
  const voiceSelect = $('avenVoiceSelect');
  const status = message => { $('avenVoiceStatus').textContent = message || ''; };
  const save = () => {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify({
        autoSpeak: state.autoSpeak, gender: state.gender, voiceURI: state.voiceURI,
        rate: state.rate, pitch: state.pitch
      }));
    } catch (_) {}
  };
  function voiceMatchesGender(voice, gender) {
    const name = (voice.name + ' ' + voice.voiceURI).toLowerCase();
    const female = /female|woman|zira|samantha|victoria|karen|moira|tessa|susan|aria|jenny|ava|luna|sara|natasha|google us english/i.test(name);
    const male = /male|man|david|mark|daniel|james|guy|alex|fred|tom|aaron|ryan|george|matthew/i.test(name);
    return gender === 'female' ? female : male;
  }
  function populateVoices() {
    if (!('speechSynthesis' in window)) {
      voiceSelect.innerHTML = '<option value="">Speech synthesis unavailable</option>';
      status('This browser does not provide speech output.');
      return;
    }
    state.voices = window.speechSynthesis.getVoices();
    const languageVoices = state.voices.filter(v => /^en(-|$)/i.test(v.lang));
    const list = languageVoices.length ? languageVoices : state.voices;
    const preferred = list.filter(v => voiceMatchesGender(v, state.gender));
    const options = preferred.length ? preferred : list;
    voiceSelect.replaceChildren();
    if (!options.length) {
      const option = document.createElement('option');
      option.value = '';
      option.textContent = 'No device voices found';
      voiceSelect.append(option);
      return;
    }
    options.forEach(voice => {
      const option = document.createElement('option');
      option.value = voice.voiceURI;
      option.textContent = voice.name + ' (' + voice.lang + ')';
      voiceSelect.append(option);
    });
    if (options.some(v => v.voiceURI === state.voiceURI)) voiceSelect.value = state.voiceURI;
    else {
      state.voiceURI = options[0].voiceURI;
      voiceSelect.value = state.voiceURI;
    }
    status(preferred.length ? 'Showing voices matching this style where identifiable.' : 'No clear gender-labelled voices found. Choose any available voice.');
  }
  function updateGenderButtons() {
    document.querySelectorAll('[data-gender]').forEach(button => button.classList.toggle('selected', button.dataset.gender === state.gender));
  }
  function openStudio() {
    modal.classList.add('open');
    populateVoices();
    updateGenderButtons();
    $('avenVoiceRate').value = String(state.rate);
    $('avenVoicePitch').value = String(state.pitch);
    $('avenVoiceRateValue').textContent = state.rate.toFixed(1) + '×';
    $('avenVoicePitchValue').textContent = state.pitch.toFixed(1);
    $('avenAutoSpeak').checked = state.autoSpeak;
  }
  function closeStudio() { modal.classList.remove('open'); }
  function selectedVoice() { return state.voices.find(v => v.voiceURI === state.voiceURI) || null; }
  function speak(text) {
    if (!('speechSynthesis' in window)) { status('Speech output is not supported in this browser.'); return; }
    const clean = String(text || '').trim();
    if (!clean) return;
    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(clean.slice(0, 4000));
    const voice = selectedVoice();
    if (voice) utterance.voice = voice;
    utterance.rate = state.rate;
    utterance.pitch = state.pitch;
    utterance.onstart = () => status('Speaking…');
    utterance.onend = () => status('Ready.');
    utterance.onerror = () => status('Could not play this voice on your device.');
    window.speechSynthesis.speak(utterance);
  }
  function stopListening() {
    if (state.recognition) {
      try { state.recognition.stop(); } catch (_) {}
      state.recognition = null;
    }
    $('avenMicBtn').classList.remove('active');
    $('avenMicBtn').textContent = '🎙 Speak';
  }
  function startListening() {
    if (!SpeechRecognition) {
      status('Speech input is not supported here. Try Chrome on Android or type your message.');
      return;
    }
    if (state.recognition) { stopListening(); return; }
    const recognition = new SpeechRecognition();
    state.recognition = recognition;
    recognition.lang = (selectedVoice() && selectedVoice().lang) || navigator.language || 'en-US';
    recognition.interimResults = true;
    recognition.continuous = false;
    let finalText = '';
    recognition.onstart = () => {
      $('avenMicBtn').classList.add('active');
      $('avenMicBtn').textContent = '■ Stop';
      status('Listening… speak now.');
    };
    recognition.onresult = event => {
      let interim = '';
      for (let i = event.resultIndex; i < event.results.length; i++) {
        const transcript = event.results[i][0].transcript;
        if (event.results[i].isFinal) finalText += transcript;
        else interim += transcript;
      }
      const input = document.getElementById('prompt');
      if (input) input.value = (finalText + interim).trim();
    };
    recognition.onerror = event => status('Microphone error: ' + event.error + '. You can still type.');
    recognition.onend = () => {
      state.recognition = null;
      $('avenMicBtn').classList.remove('active');
      $('avenMicBtn').textContent = '🎙 Speak';
      const input = document.getElementById('prompt');
      if (input && input.value.trim()) input.focus();
      status('Ready.');
    };
    try { recognition.start(); } catch (_) { state.recognition = null; status('Could not start microphone. Check browser permission.'); }
  }

  const composerFoot = document.querySelector('.composer-foot');
  if (composerFoot) {
    const actions = document.createElement('div');
    actions.className = 'aven-voice-actions';
    actions.innerHTML = '<button class="aven-voice-btn" id="avenStudioBtn" type="button">♫ Voice Studio</button><button class="aven-voice-btn" id="avenMicBtn" type="button">🎙 Speak</button>';
    composerFoot.insertBefore(actions, composerFoot.firstChild);
  }
  $('avenStudioBtn')?.addEventListener('click', openStudio);
  $('avenMicBtn')?.addEventListener('click', startListening);
  $('avenVoiceClose').addEventListener('click', closeStudio);
  $('avenVoiceDone').addEventListener('click', () => {
    state.voiceURI = voiceSelect.value;
    state.rate = Number($('avenVoiceRate').value);
    state.pitch = Number($('avenVoicePitch').value);
    state.autoSpeak = $('avenAutoSpeak').checked;
    save();
    status('Voice preferences saved on this device.');
    closeStudio();
  });
  $('avenVoicePreview').addEventListener('click', () => {
    state.voiceURI = voiceSelect.value;
    state.rate = Number($('avenVoiceRate').value);
    state.pitch = Number($('avenVoicePitch').value);
    speak('Hello. I am AVEN. Your voice experience is ready.');
  });
  $('avenVoiceRate').addEventListener('input', e => $('avenVoiceRateValue').textContent = Number(e.target.value).toFixed(1) + '×');
  $('avenVoicePitch').addEventListener('input', e => $('avenVoicePitchValue').textContent = Number(e.target.value).toFixed(1));
  document.querySelectorAll('[data-gender]').forEach(button => button.addEventListener('click', () => {
    state.gender = button.dataset.gender;
    state.voiceURI = '';
    updateGenderButtons();
    populateVoices();
  }));
  voiceSelect.addEventListener('change', () => { state.voiceURI = voiceSelect.value; });
  modal.addEventListener('click', event => { if (event.target === modal) closeStudio(); });
  document.addEventListener('keydown', event => { if (event.key === 'Escape') closeStudio(); });
  if ('speechSynthesis' in window) {
    populateVoices();
    window.speechSynthesis.addEventListener?.('voiceschanged', populateVoices);
  }

  // Speak completed assistant replies when the user has explicitly enabled the option.
  const messages = document.getElementById('messages');
  if (messages) {
    const observer = new MutationObserver(records => {
      if (!state.autoSpeak) return;
      for (const record of records) {
        if (record.type === 'childList') {
          for (const node of record.addedNodes) {
            if (node.nodeType !== 1 || !node.classList.contains('message') || !node.classList.contains('assistant')) continue;
            const bubble = node.querySelector('.bubble');
            if (bubble && bubble.textContent && bubble.textContent !== 'Connecting to AVEN…') {
              speak(bubble.textContent);
            } else if (bubble) {
              const textObserver = new MutationObserver(() => {
                if (bubble.textContent && bubble.textContent !== 'Connecting to AVEN…') {
                  textObserver.disconnect();
                  speak(bubble.textContent);
                }
              });
              textObserver.observe(bubble, {childList:true,characterData:true,subtree:true});
            }
          }
        }
      }
    });
    observer.observe(messages, {childList:true});
  }
  window.AVENVoice = {speak, openStudio, stopListening};
})();