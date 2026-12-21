const $ = selector => document.querySelector(selector)
const input = $('input'), mic = $('#mic'), statusBox = $('#status')
const voice = window.speechSynthesis
const tools = {
  get_leave_balance: 'Annual leave balance',
  get_leave_requests: 'Leave requests',
  get_assigned_assets: 'Assigned equipment',
  create_ticket: 'IT service desk',
  get_ticket_status: 'IT ticket status'
}
const modes = {gemini:'Gemini', cache:'Cached policy', fallback:'Handbook fallback', abstained:'No supporting policy'}
let busy = false, recording = false, recorder, timer

function el(parent, tag, text, cls = '') {
  const node = document.createElement(tag)
  node.textContent = text
  node.className = cls
  parent.append(node)
  return node
}

function controls() {
  document.querySelectorAll('[data-q], #send, #new, .confirm, .cancel, .play, .track').forEach(button => {
    button.disabled = busy || recording
  })
  mic.disabled = busy
  mic.classList.toggle('on', recording)
  mic.setAttribute('aria-pressed', String(recording))
  mic.title = recording ? 'Stop recording' : 'Record a question'
  mic.setAttribute('aria-label', mic.title)
}

function speak(text) {
  if (!voice) {
    statusBox.textContent = 'Speech unavailable in this browser.'
    return
  }
  voice.cancel()
  const line = new SpeechSynthesisUtterance(text)
  line.voice = voice.getVoices().find(v => v.localService && v.lang.startsWith('en')) || null
  line.lang = 'en-US'
  line.onerror = e => {
    if (!['canceled','interrupted'].includes(e.error)) statusBox.textContent = 'Press Play to retry speech.'
  }
  voice.speak(line)
}

function show(data, spoken) {
  const card = el($('#log'), 'article', '', 'reply')
  el(card, 'strong', '✦  DeskPilot')
  el(card, 'div', data.answer)
  if (data.sources?.length || data.tools?.length) {
    const evidence = el(card, 'div', '', 'evidence')
    for (const src of data.sources || []) {
      const details = el(evidence, 'details', '')
      el(details, 'summary', src.id + ' · ' + src.title)
      el(details, 'div', src.body)
    }
    for (const name of data.tools || []) {
      el(evidence, 'small', 'Employee services · ' + (tools[name] || name)).title = name
    }
  }
  if (data.token) {
    for (const yes of [true, false]) {
      const button = el(card, 'button', yes ? 'Confirm ticket' : 'Cancel', yes ? 'confirm' : 'cancel')
      button.onclick = () => request('/decision', {token:data.token, confirm:yes}, spoken)
    }
  }
  const id = data.answer.match(/#(\d+)/)?.[1]
  if (data.route === 'created' && id) {
    el(card, 'button', 'Check ticket status', 'track').onclick = () => request('/chat', {text:'Check ticket '+id+' status'})
  }
  const actions = el(card, 'div', '', 'actions')
  el(actions, 'button', '▷ Play', 'play').onclick = () => speak(data.answer)
  el(actions, 'button', 'Stop').onclick = () => voice?.cancel()
  const mode = modes[data.usage?.mode]
  if (data.ms !== undefined) el(actions, 'small', [mode, data.ms+' ms'].filter(Boolean).join(' · '))
  if (spoken) speak(data.answer)
}

async function request(path, data, spoken = false) {
  if (busy || recording) return
  busy = true
  controls()
  voice?.cancel()
  statusBox.textContent = path === '/voice' ? 'Transcribing your question…' : 'Checking your request…'
  const pending = setTimeout(() => { statusBox.textContent = 'Still checking. Your request is in progress…' }, 4500)
  try {
    const options = path === '/voice' ? {body:data} : {
      headers:{'Content-Type':'application/json'}, body:JSON.stringify(data)
    }
    const res = await fetch(path, {method:'POST', ...options})
    const body = await res.json()
    if (!res.ok) throw Error(typeof body.detail === 'string' ? body.detail : 'Please try a shorter question.')
    document.querySelectorAll('.confirm,.cancel').forEach(b => b.remove())
    $('#intro').hidden = true
    const question = body.transcript || body.display
    if (question) el($('#log'), 'div', question, 'user')
    statusBox.textContent = ''
    show(body, spoken)
    $('#scroll').scrollTop = $('#scroll').scrollHeight
    return true
  } catch (error) {
    statusBox.textContent = error instanceof TypeError ? 'Connection lost. Check the server and try again.' : error.message
    return false
  } finally {
    clearTimeout(pending)
    busy = false
    controls()
  }
}

$('form').onsubmit = async event => {
  event.preventDefault()
  const draft = input.value
  if (!draft.trim() || busy || recording) return
  input.value = ''
  if (!await request('/chat', {text:draft.trim()}) && !input.value) input.value = draft
}
document.querySelectorAll('[data-q]').forEach(b => b.onclick = () => request('/chat', {text:b.dataset.q}))
$('#new').onclick = async () => {
  voice?.cancel()
  try {
    const res = await fetch('/reset', {method:'POST'})
    if (!res.ok) throw Error()
    location.reload()
  } catch { statusBox.textContent = 'Could not reset the conversation. Try again.' }
}

mic.onclick = async () => {
  if (busy) return
  if (recording) {
    if (recorder.state === 'recording') recorder.stop()
    return
  }
  busy = true
  controls()
  voice?.cancel()
  let stream
  try {
    stream = await navigator.mediaDevices.getUserMedia({audio:true})
    recorder = new MediaRecorder(stream)
    const parts = []
    recorder.ondataavailable = event => parts.push(event.data)
    recorder.onstop = () => {
      clearTimeout(timer)
      stream.getTracks().forEach(track => track.stop())
      recording = false
      const form = new FormData()
      form.append('audio', new Blob(parts, {type:recorder.mimeType}), 'question.webm')
      request('/voice', form, true)
    }
    recorder.start()
    recording = true
    timer = setTimeout(() => { if (recorder.state === 'recording') recorder.stop() }, 30000)
    statusBox.textContent = 'Listening… Tap the square to stop.'
  } catch {
    stream?.getTracks().forEach(track => track.stop())
    statusBox.textContent = 'Allow microphone access on localhost or HTTPS.'
  } finally {
    busy = false
    controls()
  }
}
