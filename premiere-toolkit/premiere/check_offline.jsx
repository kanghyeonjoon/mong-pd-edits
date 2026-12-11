// count project items whose media is offline; names of the first few
var all = walk(app.project.rootItem, []), off = [], media = 0;
for (var i = 0; i < all.length; i++) {
    var it = all[i], p = "";
    try { p = it.getMediaPath(); } catch (e) {}
    if (!p) continue;
    media++;
    try { if (it.isOffline()) off.push(it.name); } catch (e) {}
}
return JSON.stringify({media: media, offline: off.length, first: off.slice(0, 8)});
