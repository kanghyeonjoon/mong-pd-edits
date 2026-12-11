// bring offline media back online from the same paths (after the drive was away): refresh, then re-point if needed
var all = walk(app.project.rootItem, []), fixed = 0, still = [], missing = [];
for (var i = 0; i < all.length; i++) {
    var it = all[i], p = "";
    try { p = it.getMediaPath(); } catch (e) {}
    if (!p) continue;
    var offline = false; try { offline = it.isOffline(); } catch (e) {}
    if (!offline) continue;
    if (!(new File(p)).exists) { missing.push(it.name); continue; }
    try { it.refreshMedia(); } catch (e) {}
    try { if (it.isOffline()) it.changeMediaPath(p, true); } catch (e) {}   // templates (.aegraphic) say canChangeMediaPath() false but take it (2026-11-15)
    var now = true; try { now = it.isOffline(); } catch (e) {}
    if (now) still.push(it.name); else fixed++;
}
return JSON.stringify({fixed: fixed, still: still.length, stillFirst: still.slice(0, 6), missing: missing});
