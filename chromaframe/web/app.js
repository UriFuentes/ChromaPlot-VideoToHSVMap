import {selection} from './sync.js';
import {Plot} from './plot.js';

const $ = id => document.getElementById(id);
const video = $('video'), plot = new Plot($('plot'));
let token = '', generation = 0, session = null, samples = [], complete = false;
let pollTimer = null, uploadController = null, lastRender = 0, rangeTouched = false;
let metadataShown = false, available = {}, duration = 0;
const terminal = new Set(['ready','failed','cancelled','awaiting_quality']);

function error(message) { $('error').textContent=message; $('error').hidden=!message; }
async function request(path, data, options={}) {
  const response = await fetch(path, data === undefined ? options : {
    method:'POST',headers:{'Content-Type':'application/json','X-ChromaFrame-Token':token},
    body:JSON.stringify(data),...options});
  const value = await response.json();
  if (!response.ok) throw new Error(value.error || `Request failed (${response.status})`);
  return value;
}
function guarded(action) { return async()=>{let started;try {error(''); const work=action(); started=generation; await work;} catch(e) {
  if (started!==undefined && started!==generation) return;
  if (e.name !== 'AbortError') {error(e.message); $('cancel').disabled=true;}
}}; }
function cap() {
  const value = Number($('cap').value);
  if (!Number.isInteger(value) || value < 1 || value > 100000) throw new Error('Maximum samples must be an integer from 1 to 100,000.');
  return value;
}
async function newSession() {
  const current = ++generation;
  clearTimeout(pollTimer); uploadController?.abort();
  video.pause(); video.removeAttribute('src'); video.load();
  samples=[];complete=false;session=null;duration=0;rangeTouched=false;metadataShown=false;
  plot.reset(); $('active').textContent='No active sample.'; $('stats').textContent='No analysis yet.';
  $('export').hidden=true; $('download').disabled=true; $('quality').disabled=true;
  $('quality').replaceChildren(); $('metadata').textContent=''; $('title').textContent='2. Watch and explore';
  $('player-status').textContent='Preparing video…'; $('progress').removeAttribute('value');
  for (const name of ['range-start','range-end']) {$(name).max='0';$(name).value='0';}
  const result = await request('/api/session',{});
  if (current !== generation) return null;
  session=result.id; $('cancel').disabled=false;
  return {id:session,generation:current};
}
function valid(context) {return context && context.generation === generation && context.id === session;}
function schedule(context, delay=250) {clearTimeout(pollTimer);pollTimer=setTimeout(()=>poll(context),delay);}
async function poll(context) {
  if (!valid(context)) return;
  try {
    const result=await request(`/api/session/${context.id}?after=${samples.length}`);
    if (!valid(context)) return;
    samples.push(...result.samples); duration=result.duration || duration;
    complete=result.status==='ready' && samples.length===result.sample_count;
    $('status').textContent=`${result.phase}${result.total ? ` · ${Math.min(100,100*result.completed/result.total).toFixed(0)}%` : ''} · ${samples.length.toLocaleString()} samples`;
    if (result.total) $('progress').value=Math.min(1,result.completed/result.total);
    else if (terminal.has(result.status)) $('progress').value=complete?1:0;
    else $('progress').removeAttribute('value');
    if (result.title) $('title').textContent=result.title;
    if (result.error) error(result.error);
    $('cancel').disabled=terminal.has(result.status);
    if (result.metadata && !metadataShown) {
      metadataShown=true;
      $('metadata').textContent=`${result.metadata.title} · ${result.metadata.duration.toFixed(1)} seconds`;
      const auto=document.createElement('option'); auto.value='auto';auto.textContent='Automatic — recommended';
      $('quality').append(auto);
      for (const item of result.metadata.choices) {
        const option=document.createElement('option');option.value=item.id;
        option.textContent=`${item.width} × ${item.height} · ${item.fps || '?'} fps · ${item.codec} · ${item.size ? (item.size/1048576).toFixed(1)+' MiB' : 'size unknown'}`;
        $('quality').append(option);
      }
      $('quality').disabled=false;
    }
    $('download').disabled=result.status!=='awaiting_quality';
    if (result.playback && !video.getAttribute('src')) {video.src=`/media/${session}`; video.load();}
    for (const name of ['range-start','range-end']) $(name).max=String(Math.max(0,samples.length-1));
    if (!rangeTouched) $('range-end').value=String(Math.max(0,samples.length-1));
    if (result.aggregate) {
      const a=result.aggregate;
      $('stats').textContent=`Sampled-video average · H ${a.hue_defined?(a.hsv[0]*360).toFixed(1)+'°':'undefined'} · S ${(a.hsv[1]*100).toFixed(1)}% · V ${(a.hsv[2]*100).toFixed(1)}% · ${a.count} samples`;
    } else $('stats').textContent=samples.length ? `Partial analysis · ${samples.length} samples` : 'No analysis yet.';
    if (complete) {$('export').hidden=false;$('export').href=`/export/${session}`;}
    render(true);
    if (!terminal.has(result.status) || samples.length<result.sample_count) schedule(context, samples.length<result.sample_count?0:250);
  } catch(e) {if(valid(context)){error(`Connection or processing error: ${e.message}`);$('cancel').disabled=true;}}
}
async function upload(file, context) {
  if (!file.size) throw new Error('The selected file is empty.');
  uploadController=new AbortController();
  for (let offset=0;offset<file.size;offset+=8*1024*1024) {
    if(!valid(context)) return;
    const chunk=file.slice(offset,offset+8*1024*1024);
    const response=await fetch(`/api/session/${context.id}/upload`,{method:'POST',
      headers:{'X-ChromaFrame-Token':token,'X-Upload-Offset':String(offset),'X-Upload-Total':String(file.size)},
      body:chunk,signal:uploadController.signal});
    const result=await response.json();if(!response.ok) throw new Error(result.error);
    if(!valid(context)) return;
    $('status').textContent=`Uploading local video · ${(100*result.received/file.size).toFixed(0)}%`;
    $('progress').value=result.received/file.size;
  }
  uploadController=null;
}
$('local').onclick=guarded(async()=>{
  const maximum=cap(), path=$('path').value.trim(), file=$('file').files[0];
  if(!path&&!file) throw new Error('Choose a local file or enter its absolute path.');
  const context=await newSession();if(!valid(context)) return;
  if(!path) await upload(file,context);
  if(!valid(context)) return;
  await request(`/api/session/${context.id}/load`,{path,uploaded:!path,cap:maximum});schedule(context,0);
});
$('fetch').onclick=guarded(async()=>{
  const url=$('url').value.trim();if(!url) throw new Error('Enter a YouTube URL.');
  const context=await newSession();if(!valid(context)) return;
  await request(`/api/session/${context.id}/metadata`,{url});schedule(context,0);
});
$('download').onclick=guarded(async()=>{
  const maximum=cap(), context={id:session,generation};
  $('download').disabled=true;$('cancel').disabled=false;
  await request(`/api/session/${session}/load`,{format:$('quality').value,cap:maximum});schedule(context,0);
});
$('cancel').onclick=guarded(async()=>{
  uploadController?.abort();uploadController=null;
  if(session){const context={id:session,generation};await request(`/api/session/${session}/cancel`,{});schedule(context,0);}
});
function render(force=false) {
  const now=performance.now();if(!force&&now-lastRender<(samples.length>10000?200:100)) return;
  lastRender=now;
  const radius=Math.max(0,Math.min(100000,Number($('radius').value)||0));
  const selected=selection(samples,video.currentTime||0,$('mode').value,radius,$('units').value,complete);
  const range=[Number($('range-start').value),Number($('range-end').value)].sort((a,b)=>a-b);
  $('start-label').textContent=samples[range[0]] ? `${range[0]} · ${samples[range[0]].timestamp_s.toFixed(2)}s` : '0';
  $('end-label').textContent=samples[range[1]] ? `${range[1]} · ${samples[range[1]].timestamp_s.toFixed(2)}s` : '0';
  plot.update(samples,selected,rangeTouched?range:[0,-1]);
  const sample=samples[selected.active];
  $('active').textContent=sample ? `Sample ${sample.index} · ${sample.timestamp_s.toFixed(3)}s · H ${sample.hue_defined?(sample.hsv[0]*360).toFixed(1)+'°':'undefined'} · S ${(sample.hsv[1]*100).toFixed(1)}% · V ${(sample.hsv[2]*100).toFixed(1)}%`
    : samples.length ? 'No analyzed sample at this playback position yet.' : 'No active sample.';
}
for(const name of ['mode','radius','units','range-start','range-end']) $(name).addEventListener('input',()=>{
  if(name.startsWith('range-')) rangeTouched=true;render(true);
});
for(const event of ['seeked','timeupdate','pause','loadedmetadata']) video.addEventListener(event,()=>render(event==='seeked'));
video.addEventListener('loadedmetadata',()=>{$('player-status').textContent=`Silent playback · ${video.duration.toFixed(1)} seconds`;});
video.addEventListener('waiting',()=>{$('player-status').textContent='Buffering…';});
video.addEventListener('playing',()=>{$('player-status').textContent='Playing · silent video';});
video.addEventListener('error',()=>{if(video.getAttribute('src')) error('The browser could not play the prepared video. Try a current Edge/Chrome browser and check your FFmpeg H.264 support.');});
$('plot').addEventListener('plot-error',event=>error(`Plot error: ${event.detail.message}`));
function frame(){if(!video.paused&&!document.hidden)render(); if(video.requestVideoFrameCallback)video.requestVideoFrameCallback(frame);else requestAnimationFrame(frame);}
document.addEventListener('visibilitychange',()=>{if(!document.hidden)render(true);});
document.addEventListener('keydown',event=>{
  if(event.code==='Space'&&!['INPUT','SELECT','BUTTON','TEXTAREA','VIDEO'].includes(document.activeElement.tagName)){
    event.preventDefault();if(video.src){if(video.paused)video.play().catch(e=>error(e.message));else video.pause();}
  }
});
try {
  const info=await request('/api/capabilities');token=info.request_token;available=info.tools;
  $('dependencies').textContent=Object.entries(available).map(([name,value])=>`${name}: ${value.available?value.version+'\n  '+value.path:value.error}`).join('\n\n');
  const mediaReady=available.ffmpeg.available&&available.ffprobe.available;
  $('local').disabled=!mediaReady;$('fetch').disabled=!mediaReady||!available['yt-dlp'].available;
  $('status').textContent=mediaReady?'Ready to load a video.':'Install FFmpeg and ffprobe, then restart ChromaFrame.';
  await plot.initialize();frame();
} catch(e){error(`Application initialization failed: ${e.message}`);}