// open the episode's project (or make it) as the active one; projects the user has open stay open
var open = false, existed = (new File(D.proj)).exists;
for (var i = 0; i < app.projects.numProjects; i++) if (same(app.projects[i].path, D.proj)) open = true;
app.enableQE();
if (!same(app.project.path, D.proj)) {
    if (open || existed) app.openDocument(D.proj, true, true, true);
    else app.newProject(D.proj);
}
if (!same(app.project.path, D.proj)) throw Error("could not make " + D.proj + " the active project: " + app.project.path);
var out = {imported: 0, created: !existed};
for (var b in D.bins) {
    var bn = binNamed(b), need = [];
    for (var i = 0; i < D.bins[b].length; i++) if (!byPath(D.bins[b][i])) need.push(D.bins[b][i]);
    if (need.length) { app.project.importFiles(need, true, bn, false); out.imported += need.length; _paths = null; }
}
var s = seqByName(D.seq);
if (!s) { qe.project.newSequence(D.seq, D.preset); s = seqByName(D.seq); }
app.project.openSequence(s.sequenceID);
app.enableQE(); var q = qe.project.getActiveSequence();
var nv = s.videoTracks.numTracks, na = s.audioTracks.numTracks;
if (nv < D.nv) q.addTracks(D.nv - nv, nv, 0);
if (na < D.na) q.addTracks(0, 0, D.na - na);
s = seqByName(D.seq);
out.seq = s.sequenceID; out.vt = s.videoTracks.numTracks; out.at = s.audioTracks.numTracks;
var miss = []; _paths = null;
for (var b in D.bins) for (var i = 0; i < D.bins[b].length; i++) if (!byPath(D.bins[b][i])) miss.push(D.bins[b][i]);
out.missing = miss;
app.project.save();
return JSON.stringify(out);
