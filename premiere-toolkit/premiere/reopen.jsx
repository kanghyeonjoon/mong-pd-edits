// save, close and reopen the project so Premiere re-reads graphics template media after the drive was away
var path = app.project.path, seq = app.project.activeSequence ? app.project.activeSequence.sequenceID : null;
app.project.save();
app.project.closeDocument(1, 0);
var ok = app.openDocument(path, true, true, true);
var s = null;
for (var i = 0; i < app.project.sequences.numSequences; i++) if (app.project.sequences[i].sequenceID === seq) s = app.project.sequences[i];
if (s) app.project.openSequence(s.sequenceID);
return JSON.stringify({opened: ok, path: app.project.path, seq: s ? s.name : null});
