// render frames D.f0..D.f1 of the sequence to D.out with an encoder preset (Premiere's own export, not the QE frame grab)
var s = guard(D);
s.setInPoint(D.f0 / 25); s.setOutPoint(D.f1 / 25);
var res = s.exportAsMediaDirect(D.out, D.preset, 1);
s.setInPoint(0); s.setOutPoint(Math.round(s.end / FT) / 25);
return JSON.stringify({res: String(res), out: D.out, exists: (new File(D.out)).exists});
