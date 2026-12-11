"""Audit measured caption groups; no Premiere mutation or image recognition.

Input: {"fps":25,"groups":[{"id":"label-a","start":1,"end":3,
 "background":{"start":1,"end":3,"rect":[100,450,200,30]},
 "label_rect":[104,454,192,22],"title_rect":[100,490,700,60],
 "minimum_gap":6,"text_visible_start":1.08,"background_visible_start":1.08}]}
Rectangles use one consistent image coordinate system. Visibility times are
measured from actual output, not inferred from the clip's timing.
Usage: python audit_caption_groups.py groups.json --output audit.json
"""
import argparse
import json
import math
from pathlib import Path

def rect(value):
    if len(value) != 4 or any(not math.isfinite(float(x)) for x in value):
        raise ValueError('rect requires four finite numbers')
    x,y,w,h=map(float,value)
    if w <= 0 or h <= 0: raise ValueError('rect size must be positive')
    return x,y,w,h

def audit(data):
    fps=float(data['fps'])
    if not math.isfinite(fps) or fps<=0: raise ValueError('fps must be positive')
    issues=[];samples=set()
    for g in data['groups']:
        ident=g['id'];start=float(g['start']);end=float(g['end'])
        if not all(map(math.isfinite,[start,end])) or start<0 or end<=start:
            raise ValueError(f'{ident}: invalid interval')
        first=round(start*fps);last=round(end*fps)-1
        if last<first: raise ValueError(f'{ident}: shorter than one frame')
        samples.update([first,min(first+1,last),min(first+3,last),(first+last)//2,last])
        bg=g.get('background')
        if bg:
            if abs(float(bg['start'])-start)>0.1/fps or abs(float(bg['end'])-end)>0.1/fps:
                issues.append({'id':ident,'problem':'background_interval_mismatch'})
            if 'rect' in bg and 'label_rect' in g:
                x,y,w,h=rect(bg['rect']);a,b,c,d=rect(g['label_rect'])
                if a<x or b<y or a+c>x+w or b+d>y+h:
                    issues.append({'id':ident,'problem':'label_outside_background'})
            if 'rect' in bg and 'title_rect' in g:
                x,y,w,h=rect(bg['rect']);a,b,c,d=rect(g['title_rect'])
                if x<a+c and a<x+w:
                    gap=b-(y+h)
                    if gap<float(g.get('minimum_gap',0)):
                        issues.append({'id':ident,'problem':'label_title_gap','gap':gap})
        if 'text_visible_start' in g and 'background_visible_start' in g:
            if float(g['background_visible_start'])<float(g['text_visible_start'])-0.1/fps:
                issues.append({'id':ident,'problem':'background_visible_before_text'})
    return {'groups':len(data['groups']),'issues':issues,
            'capture_frames':sorted(samples),'fps':fps,
            'scope':'Measured geometry/timing only; actual frames and transitions still require review.'}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('input',type=Path);p.add_argument('--output',type=Path)
    args=p.parse_args();result=audit(json.loads(args.input.read_text(encoding='utf-8-sig')))
    content=json.dumps(result,ensure_ascii=False,indent=2)
    if args.output:args.output.write_text(content,encoding='utf-8')
    else: print(content)

if __name__=='__main__':main()
