var s = guard(D), done = 0;
for (var i = LO; i < HI; i++) { var r = D.rows[i]; caption(s, r.vt, r); done++; }
app.project.save();
return JSON.stringify({done: done, last: D.rows[HI - 1].name});
