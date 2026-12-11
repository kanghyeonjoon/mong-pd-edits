// Exercise generated JSX against a strict host mock. This is not Premiere UI validation.
const fs = require('node:fs');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const [snapshotPath, dryPath, applyPath, capturePath] = process.argv.slice(2);
const input = JSON.parse(fs.readFileSync(snapshotPath, 'utf8'));
const dry = fs.readFileSync(dryPath, 'utf8');
const apply = fs.readFileSync(applyPath, 'utf8');

function host(options = {}) {
  const saved = JSON.parse(JSON.stringify(input));
  let saves = 0, copies = 0, failed = false, captured = null;
  function Time() { this.ticks = '0'; }
  const arrays = a => Object.assign(a, {numItems:a.length, numTracks:a.length});
  function makeClip(row) {
    const obj = {nodeId: row.node, name: row.name, disabled: row.disabled,
      getSpeed: () => row.speed, projectItem: {getMediaPath: () => row.media},
      getMGTComponent: () => row.mgt ? {} : null};
    for(const field of ['start','end','inPoint','outPoint']) {
      Object.defineProperty(obj,field,{
        get:()=>({ticks:row[field]}),
        set:value=>{
          if(options.failNode===row.node && field==='outPoint' && !failed) {failed=true;throw Error('injected failure');}
          row[field] = value.ticks;
        }
      });
    }
    obj.components = arrays(row.components.map(cp=>({matchName:cp.name, properties:arrays(cp.properties.map(p=>({
      displayName:p.name, getValue:()=>p.value, isTimeVarying:()=>Boolean(p.keys),
      getKeys:()=>p.keys.map(k=>({ticks:k.ticks})), getValueAtKey:k=>p.keys.find(v=>v.ticks===k.ticks).value
    })))})));
    return obj;
  }
  const tracks = kind => {
    const rows = saved.clips.filter(c=>c.type===kind);
    return arrays(Array.from({length:Math.max(-1,...rows.map(c=>c.track))+1},(_,track)=>({
      clips:arrays(rows.filter(c=>c.track===track).map(makeClip)),isLocked:()=>options.lockTrack===track
    })));
  };
  const seq={sequenceID:saved.sequence,name:saved.name,end:saved.end,videoTracks:tracks('video'),audioTracks:tracks('audio')};
  const hostString=v=>options.es3Precision&&typeof v==='number'?Number(v.toPrecision(14)).toString():String(v);
  const context=vm.createContext({Time,JSON,Error,String:hostString,app:{project:{path:'C:/demo/current.prproj',
    activeSequence:seq,sequences:Object.assign([seq],{numSequences:1}),save:()=>{saves++;}}},
    File:function(path){this.exists=false;this.fsName=path;this.copy=()=>{copies++;return true;};
      this.open=()=>true;this.write=text=>{captured=JSON.parse(text);return true;};this.close=()=>true;}});
  return {saved, run:script=>JSON.parse(vm.runInContext(script,context)), counts:()=>({saves,copies}),captured:()=>captured};
}
let h=host(); assert.equal(h.run(dry).status,'dry_run'); assert.deepEqual(h.saved,input); assert.equal(h.counts().saves,0);
h=host(); assert.equal(h.run(apply).status,'applied_and_saved'); assert.equal(h.run(apply).status,'already_applied'); assert.equal(h.counts().copies,1);
h=host(); h.saved.clips[0].start='1'; assert.throws(()=>h.run(apply),/changed/); assert.equal(h.counts().saves,0);
h=host(); h.saved.clips[0].components[0].properties[0].value=999; assert.throws(()=>h.run(apply),/Style/);
h=host({lockTrack:2}); assert.throws(()=>h.run(apply),/locked/); assert.equal(h.counts().copies,0);
h=host({failNode:'text'}); assert.throws(()=>h.run(apply),/Apply failed/); assert.deepEqual(h.saved,input);
h=host();const capture=fs.readFileSync(capturePath,'utf8');assert.equal(h.run(capture).project_modified,false);
assert.equal(h.captured().clips.length,input.clips.length);assert.deepEqual(h.saved,input);assert.equal(h.counts().saves,0);
let checks=7;
const animated=input.clips.find(c=>c.components.some(cp=>cp.properties.some(p=>p.keys?.length)));
if(animated){
  function animatedProp(host){return host.saved.clips.find(c=>c.node===animated.node).components.flatMap(c=>c.properties).find(p=>p.keys?.length);}
  h=host();animatedProp(h).value=123;assert.equal(h.run(dry).status,'dry_run');checks++;
  h=host();animatedProp(h).keys[0].value=123;assert.throws(()=>h.run(dry),/Style/);checks++;
  h=host();animatedProp(h).keys[0].ticks='1';assert.throws(()=>h.run(dry),/Style/);checks++;
}
h=host({es3Precision:true});h.saved.clips[0].components[0].properties[0].value=50.00000000000001;
assert.equal(h.run(dry).status,'dry_run');checks++;
h=host({es3Precision:true});h.saved.clips[0].components[0].properties[0].value=50.01;
assert.throws(()=>h.run(dry),/Style/);checks++;
console.log(JSON.stringify({adapter_mock_checks:checks,passed:true,live_premiere_test:false}));
