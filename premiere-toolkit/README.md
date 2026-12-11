# premiere-toolkit

인터뷰 영상 한 편을 촬영 원본에서 Premiere 시퀀스까지 만들고, 사람이 다듬는 동안 점검하는 도구입니다.
한 편마다 작업 폴더 하나(`scripts/`, `premiere/`, `analysis/`, `work/`)를 두고, 편마다 `scripts/cams.py`(카메라·동기화)와
`scripts/spec.py`(편집 구성표, 여기서는 예시)만 새로 씁니다.

- `scripts/`: Python 도구. Premiere는 `run_premiere.py` → `pp.cjs` → CEP 브리지(localhost:9801)로 움직입니다.
- `premiere/`: Premiere 안에서 도는 ExtendScript(JSX). `lib.jsx`가 공통 도구이고, 단계마다 파일 하나입니다.

## Premiere 빌드

미리보기 v3 구성(`analysis/edit_plan.json`)을 기획안9 템플릿과 값으로 Premiere 시퀀스에 올리는 스크립트입니다. 기획안10의 빌드(`기획안10_편집/premiere/README.md`)를 옮겨 왔고, 11·12 미리보기에서 바뀐 규칙을 따릅니다. 11편과 12편의 스크립트는 같고, 편마다 `cams.py`와 구성표만 다릅니다.

자산은 프로젝트 옆 `Assets/`(그래픽, 설명사진, 효과음, 배경음, 목소리)와 `Templates/`(기획안9 MOGRT 복사본, 자막 바 템플릿)에 둡니다.

### 실행 순서

`PY=~/클로드코드/client/_tools/asr-venv/bin/python`로 두고, 편 작업 폴더에서 실행합니다. `ffmpeg`가 있는 `~/.local/bin`을 PATH에 넣습니다.

1. `$PY scripts/build_premiere.py --copy`: `premiere/data/*.json`을 만들고 자산을 외장하드로 복사합니다. 내용이 같은 파일은 다시 쓰지 않습니다.
2. `$PY scripts/premiere_build.py`: 아래 단계를 차례로 실행하고, 끝나면 타임라인을 다시 읽어 데이터와 대조합니다(`census_check.py`, `check_in`). 중간에 끊기면 그 단계 이름을 붙여 다시 실행합니다(예: `premiere_build.py step05_captions`).
   - `step01_setup`: 프로젝트를 열거나 새로 만듭니다(열려 있던 다른 프로젝트는 그대로 둡니다). 원본·그래픽·사진·음향·목소리를 가져오고 시퀀스와 트랙(영상 20, 오디오 5)을 만듭니다.
   - `step01b_subclips`: 카메라 원본마다 영상 전용·음성 전용 서브클립을 만듭니다.
   - `step02_cameras`: V1·V2 카메라
   - `step03_voice`: A1 목소리(Adobe Podcast), A5 카메라 마이크(꺼 둠)
   - `step04_stills`: 자막 바(V5, 편집 가능한 템플릿), 질문 바(V5), 패널(V4), 설명사진(V3), 로고(V20)
   - `step05_captions`: 자막(기획안9 MOGRT와 등장 효과)
   - `step06_audio`: 효과음(A2·A3)과 배경음(A4)
   - `lumetri`: 원샷 카메라 색 보정
   - `step09_transitions`: 스펙에서 `trans`로 고른 질문의 회전·흐림·화이트 전환
3. `$PY scripts/calibrate_lumetri.py`: 원샷 카메라의 Lumetri 노출을 미리보기의 벽 밝기에 맞춥니다(1프레임 내보내기로 잼). 결과는 `analysis/lumetri_exposure.json`입니다. 그다음 `build_premiere.py`를 다시 돌리고 `run_premiere.py lumetri`로 모든 원샷에 적용합니다.

모든 단계는 같은 이름의 클립이 이미 있으면 건너뜁니다.

### 기획안10과 다른 점 (11·12 미리보기 규칙)

- **목소리:** A1은 Adobe Podcast로 소음을 줄인 목소리입니다(`work/audio48/<마이크>_enhanced.wav`를 스테레오로 바꿔 `Assets/Voice/`에 둠). 카메라 마이크 원음은 같은 자리에 A5로 넣고 트랙을 꺼 두었습니다. Enhance가 어색한 곳은 A5 클립을 켜서 쓰거나 섞습니다. 마지막 클립은 마지막 말 뒤 `cams.END_TAIL`만큼 두고 페이드합니다(뒤에 스태프 목소리가 있음).
- **패널 화자 화면:** 패널 왼쪽 창은 그때 말하는 사람을 보여 줍니다. 이어 붙은 패널(12편 오늘의 세 줄 정리 → 주치의께 여쭤볼 세 가지)은 화자 창을 한 덩어리로 맞추고, 앞 패널은 다음 패널이 들어오는 프레임에서 끝납니다.
- **설명사진:** 아래 화면이 바뀌는 곳(다른 화자, 패널, 질문 화면, 다음 사진)에서는 페이드 없이 바로 들어오고 나갑니다.
- **전환:** 스펙에서 `trans`로 고른 질문 중, 원샷에서 풀샷으로 넘어가는 곳에만 넣습니다(11편 2곳, 12편 4곳, 미리보기와 같음).
- **질문 바:** 질문 앞 0.15초부터 다음 말 앞까지입니다(`render_preview.q_span`).
- **마지막 "감사합니다":** 자막 바 없이 그 말과 함께 엔딩 문구가 나옵니다.
- **강조:** 질문 바나 패널이 들어오면 끝납니다. 두 단 강조는 스펙의 `at=` 단어에서 둘째 단이 나옵니다.
- **자막 바:** 처음부터 편집 가능한 템플릿(`Templates/SHOW_Bar_F.mogrt`, `SHOW_Bar_M.mogrt`)입니다. 기획안10의 바와 모양이 같고, 이름만 원장A로 바꿨습니다. PNG 바도 `Assets/gfx/`에 있습니다.
- **색:** 기획안9 Lumetri 값(기획안10과 같음)을 쓰고, 노출만 카메라 파일마다 미리보기 밝기에 맞춥니다. 미리보기는 1S7A 카메라만 곡선으로 밝혔습니다(`cams.GRADE`). 풀샷은 보정하지 않습니다.

### 트랙

| 트랙 | 내용 |
|---|---|
| V1 / V2 | 카메라 원샷 / 풀샷·패널 화자 창 |
| V3 | 설명사진(70.4→72.5% 확대), 질문 전환의 화이트 |
| V4 | 설명 패널 |
| V5 | 자막 바(템플릿), 질문 바 |
| V6 / V7 / V8 | 이름 / 직함 / 대사 |
| V9 / V10 | 질문 바의 Q / 질문 문구 |
| V11 ~ V16 | 패널 제목, 항목 1~4, 출처 |
| V17 / V18 | 강조 자막 / 태그 |
| V19 / V20 | 엔딩 인사 / 로고 |
| A1 / A2·A3 / A4 / A5 | 목소리(Adobe Podcast) / 효과음 / 배경음 / 카메라 마이크(꺼짐) |

### 확인과 고치기

- 타임라인 읽기: `scripts/timeline_dump.py f0 f1`, 트랙 대조: `run_premiere.py census` 다음 `scripts/census_check.py`
- 화면 한 장: `scripts/premiere_stills.py 이름:프레임` (Premiere 내보내기로 1프레임, QE exportFramePNG는 쓰지 않음)
- 사용자가 Premiere에서 직접 편집하기 시작하면 데이터로 다시 놓는 단계(step02~09, sync_ends, step08_restyle, clear_captions)를 돌리지 않습니다. 기획안10처럼 지금 타임라인을 읽고 그 자리에서 고칩니다.
- 함정(MOGRT가 트랙 2분을 덮음, 시작점 프레임 내림, 4K 템플릿 비율 50 등)은 기획안10 README의 '주의할 점'과 같습니다.
- **자막 바 템플릿은 Premiere가 쉴 때 넣습니다.** 새 미디어를 가져온 직후 Premiere가 오디오 파형 파일(Peak Files)을 만드는 동안에는, Premiere가 만든 템플릿(자막 바)을 넣으면 오류 없이 실패합니다. 돌려준 클립은 0프레임에 있고 트랙에는 아무것도 생기지 않습니다(2026-10-31, 11편에서 85개 중 2개). 기획안9 MOGRT(자막)는 그때도 들어갔습니다. 그래서 step01_setup 뒤에는 CPU가 내려갈 때까지 기다리고, 끝나면 `census_check.py`로 빠진 바를 찾아 다시 넣습니다.
- 확인 화면을 뽑을 때 `-ss 프레임/25 + 0.001`로 자르면 한 프레임 뒤가 나옵니다. 프레임을 정확히 맞출 때는 `select='eq(n, …)'`로 뽑습니다.

## 도구 목록

### `scripts/`

| 파일 | 하는 일 |
|---|---|
| `asr.py` | Transcribe a 16 kHz mono WAV with faster-whisper and keep word timestamps. |
| `build_plan.py` | Turn spec.py into a timed edit plan (analysis/edit_plan.json). |
| `build_premiere.py` | Write the data files for the 기획안11/12 Premiere build: the preview v3 composition (analysis/edit_plan.json) with |
| `build_retry_1208.py` | Run premiere_build.py and, when a step fails because Premiere was busy (a caption bar template that "did not land", |
| `calibrate_lumetri.py` | Match each one-shot camera's Lumetri exposure to the preview's wall brightness, through Premiere's own exporter. |
| `cams.py` | Camera sources, sync offsets and Premiere-style Motion (scale %, position) for 기획안17. |
| `cap_bounds_1127.py` | Plan caption changes that fall on speech next to the pause between two lines (사용자 2026-11-27 8:14 "자막이 안맞아": |
| `cap_units_1127.py` | Plan the emphasis edges (V17 against the name-bar group or a question around it) that fall on speech next to the pause |
| `caption_review.py` | Line up every dialogue caption (V8) of the live timeline with the words under it (read only). |
| `caption_sync.py` | Line up every spoken caption of the live timeline with the speech under it (read only, for now). |
| `caption_vs_script.py` | Shown caption text (L lines) against the written script: short replacements are likely ASR mishearings (15편 "물과 술로" → 솔로). |
| `census_check.py` | Compare the timeline read back by census.jsx (work/census.json) with the step data, track by track. |
| `draft_turns.py` | Draft spec TURNS from kept ranges and the ASR words (15·16편): one L(say, text) per caption-sized phrase. |
| `dup_audit.py` | Where the same words are on screen twice (레퍼런스 채널 rule: one utterance, one caption). |
| `enhance_import.py` | Bring an Adobe Podcast "Enhance Speech" result back as a main-mic WAV the renderer can use. |
| `export_ame.py` | Export the whole sequence through Adobe Media Encoder (the same preset as export_full.py, H.264 Match Source - High |
| `export_full.py` | Export the whole sequence for upload through Premiere's own exporter (H.264, Match Source - High bitrate, as the |
| `export_review.py` | Export review files: captions SRT and a readable cut list (Korean). |
| `face_sync.py` | The speaker's caption and the face on screen change together (사용자 2026-11-01 on 11편: 3:43.80 원장B's bar |
| `fonts.py` | Measure text width from a font file's cmap + hmtx (no external deps). |
| `heard_edit.py` | heard.py EPDIR: join the plan's islands from the mic WAV, transcribe the edit, and diff it against the spec's words. |
| `heard_vs_script.py` | Where the live edit says something the plan does not, or leaves out something it does (read only): the words |
| `layer_audit.py` | Caption layers that should come and go together, checked on the live timeline (read only; work/census.json from |
| `layer_fix.py` | Two captions never on screen at once (사용자 2026-11-01 on 11편 9:55.20: the answer's emphasis "다음 진료까지 |
| `lips.py` | Mouth strips from both one-shot cameras over a stretch of master time, to see who is talking. |
| `listen_live.py` | Re-transcribe the whole live timeline as it plays now (read only): the A1 voice put at its timeline places |
| `listen_window.py` | listen.py WAV T0 T1 [T0 T1 ...]: whisper on short windows, no VAD, no prompt (what is really said there). |
| `live_audit_1127.py` | Read-only audit of the live 15편 timeline against the voice under it (2026-11-27 review, 사용자 "효과음을 무음구간에 |
| `live_listen.py` | Hear a stretch of the live timeline as it is edited now (read only): the A1 voice clips under it are joined from |
| `loud_strip.py` | 10 ms loudness of the live voice (work/pause/audio16k.raw, timeline seconds) or of the main mic source |
| `make_bar_mogrt.py` | Make the caption bar as a Premiere graphic template, so each bar on the timeline can be edited in Premiere |
| `make_sfx_clean.py` | Clean sound effects for 클라이언트 (user 2026-11-11: "효과음 마다 다 그래서 효과음을 다시 넣던가 해" — every effect crackled). |
| `ne_captions.py` | Dialogue captions that are only "네" (사용자 2026-11-01 on 11편 2:34.92, bar "원장A / 네": "이렇게 네 하나만 |
| `pause_plan.py` | Tighten the pauses of the live timeline the 레퍼런스 채널 way (user 2026-10-31 on 11편: "공백이 너무 긴데 이런구간들 없게 |
| `peek.py` | Re-transcribe short windows of the master timeline without VAD and print |
| `pp.cjs` | Premiere bridge client with a configurable timeout. |
| `premiere_build.py` | Build the episode's Premiere project from premiere/data, step by step (premiere/README.md), stopping at the first error. |
| `premiere_stills.py` | Grab single frames from Premiere through its own exporter (a 1-frame render each; QE exportFramePNG can hang). |
| `qa_islands.py` | Check every cut of the edit plan against the main mic's speech detector: an island that starts or ends inside |
| `qbar_text.py` | Change the words of a question bar in the live timeline (user 2026-10-31: "잠 문제 -> 수면 문제로 바꿔줘"). |
| `reframe_wide.py` | Frame the DJI full shots wider so both doctors are whole (user 2026-10-31 on 11편: "풀샷이 이상한데 조금 더 원장님들이 |
| `render_premiere.py` | Render the whole Premiere sequence through Premiere's own exporter, in chunks, for checking against the preview. |
| `render_preview.py` | Render a reviewable preview MP4 of the edit plan with ffmpeg. |
| `replace_bars.py` | Put the solid v2 caption bars (make_bar_mogrt.py SOLID: denser fill, soft shadow) on V5 of the live timeline, |
| `retake_gaps.py` | gaps.py EPDIR: speech the VAD hears but no ASR word covers (hidden retakes / talk), and words stretched over > 1.3 s. |
| `ro_state.py` | Read the live 12편 timeline without making its project the active one (the user may be working in another |
| `run_premiere.py` | Run one Premiere build step through the bridge, in batches. |
| `seam_clip.py` | Every A1 voice seam where the source jumps, checked on the clean (Adobe Podcast) voice for a clipped word: sound in |
| `seam_view.py` | Words heard on the live timeline (listen_live.py) around given times, with the A1 voice seams (where the source |
| `sfx_swap.py` | Put the clean effects (make_sfx_clean.py) into the episode's Premiere project in place of the crackling ones. |
| `spec.py` | 편집 구성표 예시. 한 편마다 이 파일을 새로 씁니다. master time T = 기준 카메라 초. |
| `spot.py` | Speech probability (Silero VAD, 32 ms) and level (dB) on the main mic around a source time, |
| `sync.py` | Find the time offset between two 16 kHz mono WAVs. |
| `tight_energy.py` | Pause cuts the way the user cut 14편 by hand (2026-11-21, 370 cuts, 85 s; user 11-27 "기준 바꿔 다시 빌드"), for |
| `tight_source.py` | 레퍼런스 채널 'tight' pause cuts on the whole source voice, for build_plan.py (13편: the pauses are tightened while the |
| `timeline_dump.py` | Print every clip of the live sequence that touches a frame range (read only). |
| `vadline.py` | Speech on the main mic as one character per 0.1 s over stretches of master time. |
| `verbatim_asr.py` | Verbatim re-listen of the current edit's dialogue, to find fillers, stutters and restarts. |
| `voice_speech.py` | Where someone is speaking in the episode's Adobe Podcast voice file (A1's media), in that file's own seconds, cached |
| `wdump.py` | Print ASR words of master-time ranges compactly: wdump.py 74 120 [313 333 ...] |
| `who.py` | Who is speaking, from the two mics: A cam (원장A's mic) vs the 1S7A camera (원장B's camera). |
| `wide_crops.py` | Fit the DJI full-shot crop per WIDE segment (the DJI framing drifts). |
| `words.py` | Merge A-camera ASR words onto the master timeline T (1S7A camera time) and |
| `words_at.py` | words_at.py T0 T1 [T0 T1 ...]: the ASR words (analysis/words.json) in master-time windows, with speaker and gaps. |

### `premiere/`

| 파일 | 하는 일 |
|---|---|
| `bgm_fade.jsx` | the music is one 160 s song started again every 160 s of the first cut (BGM_0, BGM_1, ...: each loop a name). The pauses |
| `bgm_fix.jsx` | let each background music section (the A4 clips of one name, BGM_n) play on without a jump: a piece that follows the |
| `caption_polish.jsx` | dialogue captions (V8) from caption_polish.py. V8 must hold exactly D.old (name, first frame, end frame, in order), |
| `caption_retime.jsx` | move the changes between caption units and between dialogue lines to the speech (D.edits, from caption_sync.py |
| `caption_snapshot.jsx` | every caption clip's text, accent, font, size, colors and position as Premiere has them now (read only) |
| `census.jsx` | every clip on every track: [name, start frame, end frame] |
| `check_in.jsx` | read back source in/out points of camera and voice clips against the plan (ticks); writes D.out |
| `check_offline.jsx` | count project items whose media is offline; names of the first few |
| `clear_captions.jsx` | remove clips before a rebuild. D.what (optional): {bars, qbars, tracks: [video track indices to empty], sfx}; |
| `close_gaps.jsx` | close the short holes in the picture and the voice (사용자 2026-11-01 on 11편 8:09:17, an empty frame on V1, V2, A1, |
| `dlg2emph.jsx` | A caption line (V8) becomes an emphasis caption (사용자 2026-11-15 캡처 + "이거 강조자막으로 해줘"). The line is found by |
| `lib.jsx` | Shared helpers for the 기획안11/12 Premiere build (run through scripts/run_premiere.py; made from 기획안10's). |
| `list2emph.jsx` | A spoken list becomes one emphasis caption per item, each from the moment it is said to the next (사용자 2026-11-15 |
| `lumetri.jsx` | 기획안9 colour correction (SpeakerAuditV8): Lumetri Color on the one-shot cameras, values by Lumetri property index. |
| `ne_captions.jsx` | "네" captions from ne_captions.py on D.proj's sequence, whether that project is the active one or only open (guard() |
| `pause_apply.jsx` | take the pauses of D.cuts (pause_plan.py) out of the live timeline on every track (Premiere's Extract), latest first. |
| `pause_read.jsx` | what pause_plan.py needs from the live timeline: the voice pieces on A1 (with source in points and file), the |
| `picture_fix.jsx` | picture changes moved into the pause between two speakers (face_fix.py): D.rolls move the cut between two clips on |
| `qbar_text.jsx` | change the words of one question bar (D, from qbar_text.py): the bar PNG is swapped for one fitted to the new words |
| `qcard.jsx` | The PD's off-camera question as a dark card (13편, user 2026-11-08: "피디 말 나오는 부분 있으면 짜르고 질문으로 대체해줘 … |
| `reframe_wide.jsx` | put the full shots (D.rows, from reframe_wide.py) at their new Motion position and scale; the scale keys of a spin-in |
| `relink_same.jsx` | bring offline media back online from the same paths (after the drive was away): refresh, then re-point if needed |
| `render_frames.jsx` | render single frames D.frames of the live sequence with Premiere's own exporter (not the QE frame grab), keeping the |
| `render_range.jsx` | render frames D.f0..D.f1 of the sequence to D.out with an encoder preset (Premiere's own export, not the QE frame grab) |
| `reopen.jsx` | save, close and reopen the project so Premiere re-reads graphics template media after the drive was away |
| `replace_bars.jsx` | caption bars (V5) as the solid v2 bar template, on the live timeline (data from replace_bars.py; made from 기획안10's). |
| `restyle.jsx` | change colours / stroke / shadow of caption clips already on the timeline (same property order as caption()) |
| `set_text.jsx` | change the words of caption clips found by track and name (D.rows: {tr, name, old, new}), every piece of each, in |
| `sfx_swap.jsx` | Swap the sound effects for the clean ones (2026-11-11, "효과음 마다 다 그래서 효과음을 다시 넣던가 해"): each old |
| `snap_tags.jsx` | tags and whooshes go with what they belong to (face_sync.py, after caption_retime.jsx moved caption changes): a tag |
| `step01_setup.jsx` | open the episode's project (or make it) as the active one; projects the user has open stay open |
| `step01b_subclips.jsx` | video-only and audio-only subclips of each camera file (an A/V item placed on a track drags its other half onto |
| `step02_cameras.jsx` |  |
| `step03_voice.jsx` | voice clips: the Adobe Podcast voice (a WAV next to the project, r.path) on A1 and the camera mic (audio-only |
| `step04_stills.jsx` | covers the next 5 s of the track; the graphic itself runs 12 hours, so it is cut to its length) |
| `step05_captions.jsx` |  |
| `step06_audio.jsx` | sound effects on A2/A3 and the looped music on A4, at the preview mix levels |
| `step07_anim.jsx` | add the 기획안9 entrance keys to caption and question-bar clips already on the timeline |
| `step08_restyle.jsx` | re-apply text, look, position and entrance keys to caption clips already on the timeline |
| `step09_transitions.jsx` | 기획안9 spin / blur / white transitions (EndingMusicV15) on cuts from a one-shot into a full-shot question: |
| `sync_ends.jsx` | set each still / caption clip's end to the planned frame (after a timing change in the data) |
| `wide_read.jsx` | the full-shot clips (CAM_WIDE_*) on V2 as they are now: place, source in point, file, Motion position and scale, and |
