# 클라이언트 편집 규칙 엔진

기획안9에서 반복했던 검사와 그래픽 시간 수정을 Python으로 실행한다. AI에는 요약과 판단이 필요한 항목만 전달한다. Python 3.10 이상, 표준 라이브러리만 사용하며 API 키·외부 AI 호출·패키지 설치가 필요 없다.

## 지금 실행되는 기능

| 규칙 | 입력 | 결과 |
|---|---|---|
| MOGRT 길이 정리 | 속도 1인 그래픽의 타임라인·소스 In/Out | source Out 수정 계획. 문구·효과·영상·음성 보존 |
| 질문 바 유지 | 현재 풀샷 앵커와 배경·Q·본문 ID | 풀샷 시작~끝에 맞춘 그룹 시간 계획 |
| 발화 종료 맞춤 | 확인된 말끝 ticks와 관련 그래픽 ID | 그룹 종료점 축소 계획 |
| 한 줄 자막 | 확인된 자막 문구 | 줄바꿈 항목만 의미 분할 검토 목록에 추가 |
| 주 영상·음성 공백 | 지정한 트랙 | 내부 공백만 보고. 음성 자동 삭제 없음 |
| 기준 음원 | 주 트랙과 정확한 미디어 경로 | 다른 음원 사용 구간 보고 |
| 편집 보존 | 전후 스냅샷과 수정 계획 | 계획 밖 변경·누락·추가·효과 변경 검출 |
| 반복 실행 | 입력·규칙·판단·코드의 해시 | 동일 결과 캐시 재사용, 같은 수정의 중복 적용 방지 |

기획안9 당시 확대율·파일명·타임코드를 다음 영상에 고정하지 않는다. 현재 클립의 안정적인 `type:node` ID와 소스 상태를 사용한다. 사용자 수정으로 입력이 달라지면 이전 계획과 판단 파일을 거부한다.

## 실행

이 폴더에서 실행한다. `run.ps1`은 현재 PC의 Codex Python을 우선 찾고, 없으면 `python`을 사용한다. 다른 PC에서는 `python -m edit_engine ...`으로 같은 명령을 실행할 수 있다.

```powershell
.\run.ps1 rules
.\run.ps1 analyze --snapshot examples/demo-snapshot.json --decisions examples/demo-decisions.json
```

명령 결과에 실행 폴더가 표시된다. 두 번째 같은 명령은 `cache_hit: true`가 된다. 출력은 `runs/<실행 해시>/`에 보관한다.

- `summary.json`: AI가 먼저 읽을 짧은 상태·개수·검토 ID.
- `review.json`: 사람/AI의 판단이 필요한 해당 클립만 포함.
- `plan.json`: 허용된 변경 필드와 전후 값, 입력/결과 해시.
- `audit.json`: 전체 구조 검사 근거. 매번 AI에 넣지 않는다.
- `verification.json`: 오프라인 예상 결과 검사. 화면·청취 완료 표시가 아님.
- `manifest.json`: 결과 파일의 무결성 확인.

실제 데이터는 기존 기획안9 `snapshot.jsx`가 남긴 JSON 형식을 그대로 받는다. 최신 프로젝트를 새로 캡처한 후 아래처럼 실행한다.

```powershell
.\run.ps1 export-snapshot-jsx --out capture.jsx --snapshot-out 'C:\작업\current.json'
```

생성된 `capture.jsx`를 Premiere 실행 도구에서 실행하면 활성 시퀀스의 읽기 전용 스냅샷을 만든다. `--sequence`로 특정 시퀀스 ID도 지정할 수 있다. 캡처와 적용 스크립트 모두 Python에서 자동 실행하지 않으며 현재 앱 연결 수단으로 실행한다.

```powershell
.\run.ps1 analyze --snapshot 'C:\작업\current.json' --profile profiles/ep9.json
.\run.ps1 decisions-template --snapshot 'C:\작업\current.json' --out 'C:\작업\decisions.json'
.\run.ps1 analyze --snapshot 'C:\작업\current.json' --decisions 'C:\작업\decisions.json'
```

`profiles/ep9.json`은 MOGRT 길이 정리 계획을 활성화한다. 모든 트림 문제의 원인이 같다는 뜻은 아니다. 해당 원인이 확인된 작업에서 사용하고, 원인 조사만 할 때는 `normalize_mgt_span`을 false로 둔다. 꺼져 있는 그래픽의 소스 길이도 정리할지는 `include_disabled_mgt`로 결정하며 활성 상태는 바꾸지 않는다. 트랙 번호와 기준 음원은 현재 프로젝트에 맞춰 명시한다.

## 문맥 판단을 한 번만 기록하기

`decisions-template`으로 만든 파일의 해시는 그대로 두고 확인한 판단만 채운다. `examples/demo-decisions.json`에 전체 예시가 있다.

```json
{
  "schema": 1,
  "snapshot_hash": "템플릿에 생성된 실제 해시",
  "protected": ["video:사용자가고정한클립ID"],
  "question_groups": [
    {
      "id": "question-1",
      "anchors": ["video:현재풀샷ID"],
      "members": ["video:배경ID", "video:Q글자ID", "video:질문본문ID"]
    }
  ],
  "speech_groups": [
    {"id": "speech-1", "members": ["video:자막ID", "video:바ID"], "end_tick": "확인한 정수 ticks"}
  ],
  "captions": [
    {"clip": "video:자막ID", "text": "확인한 실제 문구"}
  ]
}
```

시간은 초 실수가 아닌 정수 ticks 문자열이다. Premiere의 1초는 254016000000 ticks다. 질문은 현재 풀샷 앵커에서 시간을 계산하므로 절대 초를 복사하지 않는다. 새 프로젝트에서 이름만 보고 질문·화자를 추정하지 않는다. 누락된 앵커, 충돌하는 결정, 같은 트랙의 새 겹침은 해당 그룹 수정을 보류한다. 발화 종료 규칙은 그래픽 축소만 수행한다. 잘린 음성 복원이나 뒤 전체 트랙 이동은 원음 확인과 별도 편집 결정이 필요하다.

## 수정 계획 시험과 Premiere 연결

```powershell
.\run.ps1 simulate --snapshot before.json --plan plan.json --out simulated-after.json
.\run.ps1 verify --snapshot before.json --after actual-after.json --plan plan.json --out verify.json
.\run.ps1 export-jsx --snapshot before.json --plan plan.json --out check.jsx
```

`simulate`는 JSON 사본을 만들고 실제 프로젝트를 바꾸지 않는다. `verify`는 스냅샷 전체에서 계획 밖 변경을 검사한다. 성공 0, 검증 불일치 1, 잘못된 입력/오래된 계획 2로 종료한다. 출력 파일은 기존 파일을 덮어쓰지 않는다.

`check.jsx`는 Premiere용 드라이런이다. 현재 시퀀스·모든 클립의 시간/소스/효과·잠금 상태를 확인하고 변경하지 않는다. 이 파일은 Premiere 실행 도구를 통해 실행해야 하며 파일 더블클릭이 적용 절차가 아니다.

```powershell
.\run.ps1 export-jsx --snapshot before.json --plan plan.json --out apply.jsx --enable-apply --backup 'C:\작업\새백업.prproj'
```

실행을 활성화한 JSX는 현재 상태를 먼저 대조하고 저장·백업한 뒤 그래픽 시간 필드만 변경한다. 실패 시 변경한 시간들을 복구하고 복구 실패도 보고한다. 적용 후 새 스냅샷으로 `verify`하고 실제 화면·문구 수정·트림·소리를 별도 검수한다. 열린 `.prproj` 파일을 Python으로 직접 덮어쓰지 않는다.

**기획안9 복사본으로 Premiere Pro 26.3.0 Windows 실제 적용 시험을 수행했다.** 실제 시험 기록(`validation/`)은 의뢰 프로젝트 내용이 들어 있어 공개본에서 뺐다. 다른 프로젝트의 검증 완료를 의미하지 않는다. 질문 시간만 맞춰도 페이드 때문에 첫 프레임이 비어 있을 수 있으므로 등장 효과는 `VISUAL_REVIEW`에 남긴다. 불필요한 컷, 음성 복원, 정확한 크롭, 문장 의미 분할, 생성 자료 선택은 이 버전이 자동 결정하지 않는다.

0.1.1의 전후 비교는 키프레임이 있는 속성의 현재 평가 값을 제외하고 저장된 키 시간·값을 대조한다. Lumetri처럼 2^53을 넘는 불투명한 숫자 속성은 `{"__premiere_number__":"십진 문자열"}`로 보존해 ExtendScript 숫자 리터럴의 반올림을 피한다. 일반 실수는 호스트의 직렬화 정밀도로 비교하며 ticks·문구·상태는 정확히 비교한다. 스냅샷에 없는 보간 방식 등 모든 내부 속성까지 검사했다고 해석하지 않는다.

현재 연결 런타임에는 `JSON.parse`가 없을 수 있다. 신뢰하는 생성 JSX의 실행 결과는 `return __result({result: $.evalFile(new File('절대/경로/apply.jsx'))});`처럼 문자열로 받는다. JSON 데이터 자체를 `eval`하지 않는다. 파일이 생성되거나 네이티브 편집이 끝났는데 응답만 늦을 수도 있으므로 시간 초과 후에는 산출물과 현재 상태부터 확인한다.

실제 시험에서는 재열기 뒤 CEP 요청이 지연되어 Premiere의 `창 → 확장명 → MCP for Adobe Premiere Pro` 패널을 다시 열어 복구했다. 그 뒤 대기 중인 스냅샷이 생성된 것을 확인해 재열기 검증을 완료했다. 이 상황에서 같은 쓰기 작업을 무조건 다시 실행하지 않는다.

## 토큰을 줄이는 운영 방식

1. 긴 작업 기록 대신 이 엔진을 실행한다. 프로그램 자체의 AI 호출은 0회다.
2. AI는 `summary.json`을 먼저 읽고 필요한 `review.json` 항목만 판단한다.
3. 확인한 의미·화자·질문 연결은 판단 파일에 기록한다. 같은 입력에서는 재분석하지 않는다.
4. 반복되는 수정은 규칙 함수 + 실패 사례 테스트로 승격한다. 원음/구도 판단까지 임의 숫자로 일반화하지 않는다.
5. 스냅샷·규칙·판단·코드가 변할 때만 캐시가 새로 만들어진다. 기존 사용자 수정에는 오래된 계획을 적용할 수 없다.

JSON 전송량 감소는 측정할 수 있지만 실제 LLM 토큰/비용 감소율은 모델·프롬프트에 따라 달라진다. 보장된 토큰 절감률로 보고하지 않는다.

## 확장 구조와 언어 선택

- `model.py`: 스냅샷, 정수 시간, 변경 계획, 해시, 전후 검증.
- `rules.py`: 결정적인 규칙과 검토 항목 생성. 새 규칙은 여기에 추가하고 테스트한다.
- `pipeline.py`: 캐시, 실행 기록, AI용 요약.
- `premiere.py`: 실제 편집 앱과 연결하는 어댑터 생성.

현재는 기존 Python·JSON·JSX 자산과 바로 연결되는 Python을 사용한다. 나중에 TypeScript 화면/UXP 패널이 필요하면 이 JSON 계약을 그대로 사용하고, 시간은 `BigInt` 또는 문자열로 유지한다. Rust는 프로파일링으로 병목이 확인된 대량 프레임/오디오 계산만 교체할 수 있다. 지금 별도 세 언어 구현을 중복 유지할 필요는 없다.

## 검증 명령

```powershell
python -B -m unittest discover -s tests -v
python -B tools/regression.py --archive '../premiere-auto-edit/ep9_20261014' --out regression.json
```

실제 검증 결과는 비공개 작업본의 `validation/`에 보관한다. 기본 납품은 프로젝트 반영이며 전체 인코딩·원격 업로드·파일 정리는 해당 요청이 있을 때 별도로 실행한다.
