const $=s=>document.querySelector(s), input=$('input'), mic=$('#mic'), statusBox=$('#status')
let busy=false, recorder, timer, voice=window.speechSynthesis
function el(parent,tag,text,cls=''){
 const node=document.createElement(tag); node.textContent=text; node.className=cls; parent.append(node); return node
}
function speak(text){
 if(!voice){statusBox.textContent='Speech unavailable in this browser.';return}
 voice.cancel()
 const line=new SpeechSynthesisUtterance(text)
 line.voice=voice.getVoices().find(v=>v.localService && v.lang.startsWith('en'))||null
 line.lang='en-US'
 line.onerror=e=>{if(!['canceled','interrupted'].includes(e.error))statusBox.textContent='Press Play to retry speech.'}
 voice.speak(line)
}
function scrollEnd(){ $('#scroll').scrollTop=$('#scroll').scrollHeight }
function show(data,spoken){
 const card=el($('#log'),'article','','reply')
 el(card,'strong','✦  DeskPilot');el(card,'div',data.answer)
 for(const src of data.sources||[]){
  const details=el(card,'details','');el(details,'summary',src.id+' · '+src.title);el(details,'div',src.body)
 }
 if(data.tools?.length)el(card,'small','Source · Employee services / '+data.tools.join(', '))
 if(data.token){
  for(const yes of [true,false]){
   const button=el(card,'button',yes?'Confirm ticket':'Cancel',yes?'confirm':'cancel')
   button.onclick=()=>request('/decision',{token:data.token,confirm:yes},spoken)
  }
 }
 el(card,'button','▷ Play').onclick=()=>speak(data.answer)
 el(card,'button','Stop').onclick=()=>voice?.cancel()
 if(data.ms!==undefined)el(card,'small',(data.usage?.mode ? data.usage.mode+' · ' : '')+data.route+' · '+data.ms+' ms')
 if(spoken)speak(data.answer)
}
function displayQuestion(q){$('#intro').hidden=true;el($('#log'),'div',q,'user');scrollEnd()}
async function request(path,data,spoken=false){
 if(busy||recorder?.state==='recording')return
 busy=true;voice?.cancel();statusBox.textContent=path==='/voice'?'Transcribing…':'Working…'
 try{
  const res=await fetch(path,{method:'POST',...(path==='/voice'?{body:data}:{headers:{'Content-Type':'application/json'},body:JSON.stringify(data)})})
  const body=await res.json()
  if(!res.ok)throw Error(typeof body.detail==='string'?body.detail:'Please try a shorter question.')
  document.querySelectorAll('.confirm,.cancel').forEach(b=>b.disabled=true)
  if(body.transcript)displayQuestion(body.transcript)
  if(path==='/chat')displayQuestion(body.display)
  statusBox.textContent='';show(body,spoken);scrollEnd()
 }catch(e){statusBox.textContent=e.message}finally{busy=false;input.focus()}
}
$('form').onsubmit=e=>{e.preventDefault();if(!busy&&input.value.trim()&&recorder?.state!=='recording'){request('/chat',{text:input.value.trim()});input.value=''}}
document.querySelectorAll('[data-q]').forEach(b=>b.onclick=()=>request('/chat',{text:b.dataset.q}))
$('#new').onclick=async()=>{voice?.cancel();await fetch('/reset',{method:'POST'});location.reload()}
mic.onclick=async()=>{
 if(busy)return
 if(recorder?.state==='recording'){recorder.stop();return}
 voice?.cancel()
 let stream
 try{
  stream=await navigator.mediaDevices.getUserMedia({audio:true})
  recorder=new MediaRecorder(stream)
  const parts=[]
  recorder.ondataavailable=e=>parts.push(e.data)
  recorder.onstop=()=>{
   clearTimeout(timer);stream.getTracks().forEach(t=>t.stop());mic.classList.remove('on')
   const form=new FormData();form.append('audio',new Blob(parts,{type:recorder.mimeType}),'question.webm');request('/voice',form,true)
  }
  recorder.start();timer=setTimeout(()=>recorder.stop(),30000)
  mic.classList.add('on');statusBox.textContent='Listening… Tap the microphone to stop.'
 }catch{stream?.getTracks().forEach(t=>t.stop());statusBox.textContent='Allow microphone access on localhost or HTTPS.'}
}
