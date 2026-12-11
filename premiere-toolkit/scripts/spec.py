"""편집 구성표 예시. 한 편마다 이 파일을 새로 씁니다. master time T = 기준 카메라 초.

실제 의뢰 영상의 구성표에는 대사와 촬영 메모가 들어 있어, 공개본에서는 형식만 보여 주는 이 예시로 바꿨습니다.
build_plan.py, render_preview.py, tight_energy.py, heard_vs_script.py가 이 파일을 읽습니다.

Line kinds:
  L(say, text=None, acc=None)  normal caption on the speaker bar; acc: one key word in yellow
  Q(say, bar, acc, trans=False, mute=False)  the host's question: Q bar, no normal caption
  X(say)             spoken, no caption (a panel shows it)
  E(say, style, text, tag=None, acc=None, at=None)  emphasis caption replaces the normal one
     style: "quote" (속마음 따옴표), "bq" (큰 질문), "hl" (강조), "yellow" (출연 자막, tag = 소속)
  say = the words as spoken (found among the ASR words); text = the caption as shown, "|" = next line
TURNS: (speaker, [(T0, T1), ...] kept source ranges, lines)
"""

NODJI = True        # no full shot: each speaker on her or his own camera (render_preview.duo_segments)
TIGHT = True        # tight pauses from the start (tight_source.py) and 46 px caption merging
PAUSE_TURN = 0.30   # a speaker change keeps 0.3 s
TURN_KEEP = 0.45    # only a quick change keeps its natural pause
# every pause in the clean voice cut to keep_a after the sound and keep_b before the next (tight_energy.py)
TIGHT_USER = {"keep_a": 0.06, "keep_b": 0.06, "turn": (0.12, 0.18), "section": (0.08, 0.12)}
MIN_PIECE = 0.7     # no piece under this many seconds between two cuts


def L(t, text=None, acc=None):   # a caption keeps no sentence-final period or trailing comma
    return {"k": "L", "say": t, "text": (text or t).rstrip(".,").rstrip(), "acc": acc}
def X(t): return {"k": "X", "say": t}
def Q(say, bar, acc=None, trans=False, mute=False):
    return {"k": "Q", "say": say, "bar": bar, "acc": acc, "trans": trans, "mute": mute}
def E(say, style, text, tag=None, acc=None, at=None):
    return {"k": "E", "say": say, "style": style, "text": text, "tag": tag, "acc": acc, "at": at}


NAMES = {"F": ("원장B", "원장"), "M": ("원장A", "병원장")}

WORD_FIX = []     # (T0, T1, word): kept words whisper left out or put on another take
WORD_DROP = []    # (T0, T1): words whisper heard that are not in the kept take
HARD_START = []   # a kept take starts exactly here (after a restart)
HARD_END = []     # a kept take ends exactly here

TURNS = [
    # ---------------------------------------------------------------- 도입 (인사 전 훅)
    ("F", [(12.0, 31.5)], [
        E("이런 말 한 번쯤 들어 보셨죠", "quote", "“예시 문장 하나”|“예시 문장 둘”"),
        E("그런데 정말 그럴까요?", "bq", "그런데|정말 그럴까요?", acc="정말"),
        Q("원장님, 집에서는 무엇부터 하면 될까요?", "집에서는 무엇부터 하면 될까요?"),
    ]),
    ("M", [(33.0, 58.2)], [
        L("네, 세 가지만 기억하시면 됩니다."),
        X("첫째는 체온계를 가까이 두는 겁니다"),
        X("둘째는 연락할 곳을 적어 두는 겁니다"),
        X("셋째는 챙길 것을 한곳에 모아 두는 겁니다"),
        E("오늘 꼭 기억하실 세 가지", "hl", "오늘 꼭|기억하실 세 가지", acc="세 가지"),
    ]),
]

PANELS = [
    {"title": "설명판 제목", "start": "첫째는", "end": "셋째는",
     "items": [("① 첫 번째 항목", "첫째는"), ("② 두 번째 항목", "둘째는"), ("③ 세 번째 항목", "셋째는")],
     "note": "아래 한 줄 메모"},
]

# (picture file, words where it comes in, words where it goes)
BROLL = [
    ("hf01.png", "그런데 정말", "세 가지만"),
]
