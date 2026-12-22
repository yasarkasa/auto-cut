'use strict';
const $ = id => document.getElementById(id);
const files = [], urls = [];
const formats = /\.(wav|m4a|mp3|aac|mp4|aiff?|caf|flac)$/i;
let peaks = [], duration = 0, job = null;
const stages = ['asr', 'features', 'decision', 'merge'];
const titles = ['Transcribing the recording', 'Analyzing audio and text', 'Choosing cuts', 'Rendering the edit'];
const time = s => {
  const n = Math.round(s);
  return [Math.floor(n / 3600) || null, Math.floor(n / 60) % 60, n % 60]
    .filter(x => x !== null).map(x => String(x).padStart(2, '0')).join(':');
};
function view(name) {
  for (const id of ['editor', 'busy', 'ready']) $(id).hidden = id !== name;
  $('reset').hidden = name !== 'ready';
  $('example').hidden = name !== 'editor' || files.length > 0;
  $('title').textContent = {editor:'New edit', busy:'Editing', ready:'Edit ready'}[name];
}
function draw(canvas, output) {
  const w = canvas.clientWidth, h = canvas.clientHeight;
  if (!w || !h) return;
  const scale = devicePixelRatio || 1;
  canvas.width = w*scale; canvas.height = h*scale;
  const c = canvas.getContext('2d');
  c.scale(scale,scale);
  const center = h/2;
  if (!output) {
    c.fillStyle = '#263757';
    for(let i=10; i<w; i+=12) {
      const height = i%60 === 10 ? 12 : 5;
      c.fillRect(i,0,1,height);
      c.fillRect(i,h-height,1,height);
    }
  }
  const xEnd = $('sound').currentTime / (duration || 1) * w;
  const count = Math.floor(w/4);
  for(let i=0; i<count; i++) {
    const x = (i+.5)*w/count;
    let y;
    if (output) {
      const sample = peaks.slice(Math.floor(i*peaks.length/count),Math.ceil((i+1)*peaks.length/count));
      y = h*.46*Math.sqrt(Math.max(.0001,...sample));
      c.fillStyle = x < xEnd ? '#ff9a73' : '#a7baff';
    } else {
      const t = Math.min(x, w-x)/w;
      const spread = w < 620 ? .127 : .30;
      if (t > spread) continue;
      const envelope = Math.max(.02, Math.min(1, (spread-t)*12));
      const z = x < w/2 ? x*.062 : x*.051;
      y = (.05 + .45*Math.abs(Math.sin(z)*Math.cos(z*.39)) + .36*Math.abs(Math.cos(z*4.83)))*h*.41*envelope;
      c.globalAlpha = Math.min(1,envelope*1.4);
      c.fillStyle = x < w/2 ? '#92aaff' : '#ff9b74';
    }
    c.beginPath(); c.roundRect(x-1.3,center-y,2.6,Math.max(2*y,2),1.25); c.fill();
  }
  if (output) { c.fillStyle = '#fff'; c.fillRect(xEnd,0,1.5,h); }
}
const plot = () => draw($('timeline'),true);
new ResizeObserver(() => draw($('art'),false)).observe($('art'));
new ResizeObserver(plot).observe($('timeline'));
$('sound').ontimeupdate = plot;
$('timeline').onclick = e => { if (duration) $('sound').currentTime = e.offsetX / $('timeline').clientWidth * duration; };
function error(message) {
  $('error').hidden = !message;
  $('error').textContent = message || '';
}
function tracks() {
  urls.splice(0).forEach(url => URL.revokeObjectURL(url));
  $('list').replaceChildren();
  files.forEach((file, i) => {
    const row = document.createElement('div');
    row.className='track';
    const title = document.createElement('strong');
    title.textContent = file.name;
    const sound = document.createElement('audio');
    sound.controls = true;
    sound.src = URL.createObjectURL(file);
    urls.push(sound.src);
    const del = document.createElement('button');
    del.textContent = '×';
    del.setAttribute('aria-label', 'Remove '+file.name);
    del.onclick = () => {files.splice(i,1); tracks(); error();};
    row.append(title,sound,del); $('list').append(row);
  });
  $('more').hidden = !files.length;
  $('drop').hidden = $('example').hidden = !!files.length;
  $('stemsLabel').hidden = files.length < 2;
  $('edit').disabled = !files.length;
  $('tip').textContent = files.length > 1 ? 'Recordings must start together and use the same sample rate.' : 'WAV, M4A, MP3, AIFF, CAF or FLAC. Your original files are kept.';
}
function add(items) {
  if (!items.length) return;
  if ([...items].some(f => !formats.test(f.name))) return error('Select WAV, M4A, MP3, AIFF, CAF or FLAC files.');
  error(); files.push(...items); tracks();
}
$('drop').onclick = $('more').onclick = () => $('files').click();
$('files').onchange = e => { add(e.target.files); e.target.value=''; };
document.ondragover = e => { e.preventDefault(); document.body.classList.add('drag'); };
document.ondragleave = () => document.body.classList.remove('drag');
document.ondrop = e => {
  e.preventDefault(); document.body.classList.remove('drag');
  if (!$('busy').hidden) return error('An edit is in progress. Drop the file again when it is finished.');
  if (!$('ready').hidden) $('reset').onclick();
  add(e.dataTransfer.files);
};
fetch('sample',{headers:{Range:'bytes=0-0'}}).then(r => document.body.classList.toggle('no-sample',!r.ok)).catch(() => {});
$('example').onclick = async () => {
  $('example').disabled=true;
  try {
    const r = await fetch('sample');
    if (!r.ok) throw Error();
    add([new File([await r.blob()],'tipik_ham.wav',{type:'audio/wav'})]);
  } catch {error('Could not open the sample recording. Choose your own recording.');}
  finally {$('example').disabled=false;}
};
$('reset').onclick = () => {
  $('sound').pause(); $('sound').removeAttribute('src'); $('sound').load();
  peaks=[]; duration=0; files.length=0; $('stems').checked=false;
  tracks(); view('editor'); error();
};
async function request(path,body) {
  const options = body === undefined ? {} : {method:'POST',headers:{'X-Auto-Cut':'1'},body};
  const r = await fetch(path,options);
  const data = await r.json().catch(()=>({}));
  if(!r.ok) throw Error(data.message || 'The request failed. Check the file and try again.');
  return data;
}
function result(key,r) {
  $('before').textContent=time(r.seconds); $('after').textContent=time(r.output);
  $('saved').textContent=r.cuts+(r.cuts === 1 ? ' cut' : ' cuts')+' · '+time(r.seconds-r.output)+' shorter'+(r.protected >= .5 ? ' · '+time(r.protected)+' of speech protected' : '');
  $('notice').hidden=!r.warning; $('notice').textContent=r.warning || '';
  peaks=r.peaks; duration=r.output; $('sound').src=key+'/edited.wav';
  $('downloads').replaceChildren();
  for(const name of r.files) {
    const link=document.createElement('a');
    link.href=key+'/'+name; link.download=name;
    const main=name==='edited.wav';
    if(main) link.className='primary';
    const label=({'edited.wav':'Download edited WAV','cuts.csv':'Cut list','run.json':'Run log'})[name] || name;
    link.innerHTML='<svg><use href="#down"/></svg>';
    link.append(document.createTextNode(label)); $('downloads').append(link);
  }
  view('ready');
}
$('edit').onclick = async () => {
  error(); view('busy');
  document.querySelectorAll('.track audio').forEach(a => a.pause());
  const progress=document.querySelector('progress');
  progress.removeAttribute('value');
  $('stage').textContent='Preparing files';
  const options={density:document.querySelector('[name=density]:checked').value, stems:$('stems').checked, protect:$('protect').checked, trim:$('trim').checked, count:files.length};
  job=null; $('cancel').disabled=false;
  try {
    const {key}=await request('new',JSON.stringify({need:files.reduce((sum,f)=>sum+f.size*(/wav$/i.test(f.name)?3:15),0)}));
    for (let i=0;i<files.length;i++) await request(key+'/input'+i+'.'+files[i].name.split('.').pop().toLowerCase(),files[i]);
    await request(key+'/edit',JSON.stringify(options));
    job=key; if ($('cancel').disabled) await request(key+'/cancel','');
    for(;;) {
      const data=await request(key+'/status');
      if(data.stage==='done') {error(); return result(key,data);}
      if(data.stage==='cancelled') {error(); return view('editor');}
      if(data.stage==='error') throw Error(data.message);
      const n=stages.indexOf(data.stage);
      $('stage').textContent=$('cancel').disabled ? 'Stopping' : data.note || titles[n]+(data.count>1?' · '+data.index+'/'+data.count:'');
      progress.value=n+1+(data.index-1)/data.count;
      document.querySelectorAll('li').forEach((li,i)=>li.classList.toggle('current',i===n));
      await new Promise(resolve=>setTimeout(resolve,700));
    }
  } catch (e) {view('editor'); error(e instanceof TypeError ? 'The local connection was lost. Reopen Auto-Cut.' : e.message);}
};
// During the upload there is no job yet. The disabled button then marks the request.
$('cancel').onclick = async () => {
  $('cancel').disabled=true; $('stage').textContent='Stopping';
  if (job) try {await request(job+'/cancel','');} catch {/* The status loop reports a lost connection. */}
};
