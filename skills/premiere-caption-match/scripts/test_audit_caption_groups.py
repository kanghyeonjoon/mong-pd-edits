import unittest
from audit_caption_groups import audit

class CaptionGroupTests(unittest.TestCase):
    def group(self):
        return {'id':'test','start':1,'end':3,'background':{'start':1,'end':3,'rect':[10,10,100,20]},'label_rect':[12,12,96,16],'title_rect':[10,38,300,40],'minimum_gap':6,'text_visible_start':1.08,'background_visible_start':1.08}
    def test_clean_group_and_frame_boundaries(self):
        result=audit({'fps':25,'groups':[self.group()]})
        self.assertEqual(result['issues'],[])
        self.assertEqual(result['capture_frames'],[25,26,28,49,74])
    def test_empty_background_and_overlap(self):
        g=self.group();g['background_visible_start']=1;g['title_rect'][1]=25
        result=audit({'fps':25,'groups':[g]})
        self.assertEqual({x['problem'] for x in result['issues']},{'background_visible_before_text','label_title_gap'})
    def test_label_overflow_and_timing(self):
        g=self.group();g['label_rect'][2]=120;g['background']['end']=4
        result=audit({'fps':25,'groups':[g]})
        self.assertEqual({x['problem'] for x in result['issues']},{'label_outside_background','background_interval_mismatch'})
    def test_invalid_interval(self):
        g=self.group();g['end']=g['start']
        with self.assertRaises(ValueError):audit({'fps':25,'groups':[g]})

if __name__=='__main__':unittest.main()
