"""Generate a guarded ExtendScript adapter; never invoke Premiere from Python."""
import json
from pathlib import Path
from .model import InvalidInput, apply_plan, index, normalized

# Guarded host adapter. Live test evidence is recorded separately in validation/.
TEMPLATE = r'''(function () {
    var DATA = __DATA__;
    var APPLY = __APPLY__;
    var BACKUP = __BACKUP__;
    if (typeof JSON === 'undefined' || !JSON.stringify) throw Error('JSON runtime unavailable');
    var seq = null;
    for (var q=0; q<app.project.sequences.numSequences; q++) {
        var candidate=app.project.sequences[q];
        if (String(candidate.sequenceID)===DATA.before.sequence) seq=candidate;
    }
    if (!seq) throw Error('Target sequence missing');
    function tm(value) { var t=new Time(); t.ticks=String(value); return t; }
    function props(c) {
        function stable(v) {
            if(typeof v==='number'&&Math.abs(v)>9007199254740991)return {__premiere_number__:String(v)};
            if(v instanceof Array){var a=[];for(var i=0;i<v.length;i++)a.push(stable(v[i]));return a;}
            if(v&&typeof v==='object'){var o={};for(var k in v)if(v.hasOwnProperty(k))o[k]=stable(v[k]);return o;}
            return v;
        }
        var out=[];
        for(var j=0;j<c.components.numItems;j++) {
            var cp=c.components[j], p=[];
            for(var k=0;k<cp.properties.numItems;k++) {
                var v=cp.properties[k], o={name:v.displayName};
                try{if(v.isTimeVarying()){
                    var ks=v.getKeys();o.keys=[];
                    if(ks)for(var z=0;z<ks.length;z++)o.keys.push({ticks:ks[z].ticks,value:stable(v.getValueAtKey(ks[z]))});
                }}catch(e){}
                // getValue() on a keyed property changes after seeking/rendering.
                // Its stored key times/values above are the invariant settings.
                if(!o.keys||!o.keys.length)try{o.value=stable(v.getValue());}catch(e){}
                p.push(o);
            }
            out.push({name:cp.matchName,properties:p});
        }
        return out;
    }
    function equal(a,b) {
        if(a===b)return true;
        // ExtendScript serializes native doubles with String(number), which
        // can round digits. Compare at that same host serialization precision.
        // Tick strings, key times, strings and structural checks remain exact.
        if(typeof a==='number'&&typeof b==='number')return String(a)===String(b);
        if(a===null||b===null||typeof a!=='object'||typeof b!=='object')return false;
        var k, ac=0, bc=0;
        for(k in a)if(a.hasOwnProperty(k)){ac++;if(!b.hasOwnProperty(k)||!equal(a[k],b[k]))return false;}
        for(k in b)if(b.hasOwnProperty(k))bc++;
        return ac===bc;
    }
    function inventory() {
        var map={}, count=0;
        for(var kind=0;kind<2;kind++) {
            var tracks=kind===0?seq.videoTracks:seq.audioTracks;
            for(var t=0;t<tracks.numTracks;t++)for(var i=0;i<tracks[t].clips.numItems;i++) {
                var c=tracks[t].clips[i], id=(kind===0?'video:':'audio:')+c.nodeId;
                if(map[id])throw Error('Duplicate node '+id);
                map[id]={clip:c, track:t, type:kind===0?'video':'audio',
                    locked:typeof tracks[t].isLocked==='function'&&tracks[t].isLocked()};count++;
            }
        }
        return {map:map,count:count};
    }
    function assertSnapshot(expected, live) {
        if(expected.project && String(app.project.path)!==expected.project)throw Error('Project path changed');
        if(live.count!==expected.clips.length)throw Error('Clip count changed; rebuild plan');
        if(String(seq.name)!==expected.name||String(seq.end)!==expected.end)throw Error('Sequence changed');
        for(var n=0;n<expected.clips.length;n++) {
            var e=expected.clips[n], a=live.map[e.type+':'+e.node];
            if(!a)throw Error('Clip disappeared '+e.node);
            var c=a.clip;
            if(a.track!==e.track||String(c.name)!==e.name||c.disabled!==e.disabled||c.getSpeed()!==e.speed)
                throw Error('Clip identity/state changed '+e.node);
            var fields=['start','end','inPoint','outPoint'];
            for(var f=0;f<fields.length;f++)if(String(c[fields[f]].ticks)!==e[fields[f]])
                throw Error('Clip time changed '+e.node+'.'+fields[f]);
            if((c.projectItem?c.projectItem.getMediaPath():'')!==e.media)throw Error('Media changed '+e.node);
            if((a.type==='video'&&!!c.getMGTComponent())!==e.mgt)throw Error('Graphic type changed '+e.node);
            if(!equal(props(c),e.components))throw Error('Style/keyframes changed '+e.node);
        }
    }
    var live=inventory();
    try { assertSnapshot(DATA.after,live); return JSON.stringify({status:'already_applied',mutated:false}); }
    catch(notApplied) {}
    assertSnapshot(DATA.before,live);
    for(var n=0;n<DATA.plan.patches.length;n++) {
        var p=DATA.plan.patches[n], entry=live.map[p.id];
        if(!entry||entry.locked)throw Error('Missing/locked patch target '+p.id);
    }
    if(!APPLY)return JSON.stringify({status:'dry_run',patches:DATA.plan.patches.length,mutated:false});
    if(!app.project.path||!BACKUP)throw Error('Saved project and fresh backup path required');
    var backup=new File(BACKUP);
    if(backup.exists)throw Error('Backup already exists; will not overwrite');
    app.project.save();
    if(!(new File(app.project.path)).copy(BACKUP))throw Error('Backup failed');
    var touched=[];
    function setTimes(c,values) {
        if(values.outPoint)c.outPoint=tm(values.outPoint);
        if(values.start)c.start=tm(values.start);
        if(values.end)c.end=tm(values.end);
    }
    try {
        for(var n=0;n<DATA.plan.patches.length;n++) {
            var p=DATA.plan.patches[n], c=live.map[p.id].clip, before={}, after={};
            // Save all affected time properties, including side effects of a source-out setter.
            before.start=String(c.start.ticks);before.end=String(c.end.ticks);before.outPoint=String(c.outPoint.ticks);
            for(var field in p.fields)if(p.fields.hasOwnProperty(field))after[field]=p.fields[field].after;
            touched.push({clip:c,before:before});setTimes(c,after);
        }
        assertSnapshot(DATA.after,inventory());
        app.project.save();
        return JSON.stringify({status:'applied_and_saved',patches:touched.length,backup:BACKUP,
            visual_audio_ui:'not_checked'});
    } catch(error) {
        var failures=[];
        for(var r=touched.length-1;r>=0;r--)try{setTimes(touched[r].clip,touched[r].before);}catch(e){failures.push(String(e));}
        try{assertSnapshot(DATA.before,inventory());}catch(e){failures.push(String(e));}
        throw Error('Apply failed: '+String(error)+'; rollback failures: '+failures.join(' | ')+'; backup: '+BACKUP);
    }
}());
'''


def export_jsx(snapshot, plan, destination, enable_apply=False, backup=None):
    # This adapter supports the captured shape, not arbitrary extension metadata.
    expected = apply_plan(snapshot, plan)
    required = {"name", "media", "components", "speed"}
    for clip in index(snapshot).values():
        if not required.issubset(clip):
            raise InvalidInput("Premiere export needs name, media, components, speed on all clips")
    if enable_apply and not backup:
        raise InvalidInput("--enable-apply needs --backup with a new project backup filename")
    if backup and Path(backup).suffix.lower() != ".prproj":
        raise InvalidInput("Backup must be a .prproj path")
    data = json.dumps({"before": normalized(snapshot), "after": normalized(expected), "plan": plan}, ensure_ascii=True)
    source = TEMPLATE.replace("__APPLY__", "true" if enable_apply else "false").replace("__BACKUP__", json.dumps(str(backup) if backup else None)).replace("__DATA__", data)
    with Path(destination).open("x", encoding="utf-8", newline="\n") as handle:
        handle.write(source)
    return {"file": str(Path(destination).resolve()), "mode": "apply_with_backup" if enable_apply else "dry_run",
            "executed": False, "validation_reference": "validation/LIVE_PREMIERE_20261016.md"}


def export_snapshot_jsx(destination, snapshot_out, sequence=None):
    """Generate a read-only collector without depending on an old project's helpers."""
    output = str(snapshot_out)
    if not output or Path(output).suffix.lower() != ".json":
        raise InvalidInput("Snapshot output must be a new .json file")
    # Reuse the exact property collector from the guarded mutation adapter.
    props_source = TEMPLATE[TEMPLATE.index("    function props(c)"):TEMPLATE.index("    function equal(a,b)")]
    script = r'''(function () {
    var ID=__ID__, OUT=__OUT__, seq=null;
    if(typeof JSON==='undefined'||!JSON.stringify)throw Error('JSON runtime unavailable');
    if(ID){for(var n=0;n<app.project.sequences.numSequences;n++){
        var s=app.project.sequences[n];if(String(s.sequenceID)===ID)seq=s;
    }}else{seq=app.project.activeSequence;}
    if(!seq)throw Error('Sequence missing');
__PROPS__
    var data={sequence:String(seq.sequenceID),name:String(seq.name),end:String(seq.end),project:String(app.project.path),clips:[]};
    for(var kind=0;kind<2;kind++){
        var tracks=kind===0?seq.videoTracks:seq.audioTracks;
        for(var t=0;t<tracks.numTracks;t++)for(var i=0;i<tracks[t].clips.numItems;i++){
            var c=tracks[t].clips[i];data.clips.push({type:kind===0?'video':'audio',track:t,index:i,
                node:String(c.nodeId),name:String(c.name),start:String(c.start.ticks),end:String(c.end.ticks),
                inPoint:String(c.inPoint.ticks),outPoint:String(c.outPoint.ticks),speed:c.getSpeed(),
                disabled:c.disabled,media:c.projectItem?c.projectItem.getMediaPath():'',
                mgt:kind===0&&!!c.getMGTComponent(),components:props(c)});
        }
    }
    var f=new File(OUT);f.encoding='UTF-8';
    if(f.exists)throw Error('Snapshot file exists; will not overwrite');
    if(!f.open('w'))throw Error('Cannot write snapshot');
    var written=f.write(JSON.stringify(data));f.close();
    if(!written)throw Error('Snapshot write failed');
    return JSON.stringify({snapshot:f.fsName,sequence:data.sequence,clips:data.clips.length,project_modified:false});
}());
'''
    script = script.replace("__PROPS__", props_source).replace("__ID__", json.dumps(sequence)).replace("__OUT__", json.dumps(output))
    with Path(destination).open("x", encoding="utf-8", newline="\n") as handle:
        handle.write(script)
    return {"file": str(Path(destination).resolve()), "mode": "capture_only", "executed": False}
