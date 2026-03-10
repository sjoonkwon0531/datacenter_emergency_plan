# S.T DC — 데이터센터 디지털 트윈 시뮬레이터

> 제46회 인천광역시과학전람회 출품작  
> **"데이터센터 화재 피해 최소화를 위한 통합 대응 시스템 연구"** 의 개념 구현

[![GitHub Pages](https://img.shields.io/badge/Live%20Demo-GitHub%20Pages-blue)](https://[your-username].github.io/stdc-twin/)

---

## 🔍 프로젝트 개요

데이터센터 화재 발생 시 **탐지 → 분류 → 격리 → 진압 → 복구** 의 5단계 통합 대응 흐름을
디지털 트윈(Digital Twin) 기술로 시각화한 시뮬레이터입니다.

| 기능 | 설명 |
|------|------|
| 실시간 센서 시뮬레이션 | 온도·연기·전류·배터리 전압 다중 센서 복합 모니터링 |
| 화재 유형 자동 분류 | 전기 아크형 vs 배터리 열폭주형 자동 판별 및 대응 권고 |
| 자동 격리·전원 차단 | 화재 구역 선택적 격리, 인접 랙 연쇄 확산 시뮬레이션 |
| 데이터 위험 점수 | DB/스토리지 구역 오염 정도 0~100 실시간 표시 |
| 복구 우선순위 생성 | 서비스 의존성 기반 자동 복구 순서 (인증→네트워크→DB→앱→포털) |

---

## 🚀 실행 방법

### 방법 1 — GitHub Pages (브라우저에서 바로 실행)
아래 링크에서 바로 사용 가능합니다:  
👉 **https://[your-username].github.io/stdc-twin/**

### 방법 2 — 로컬에서 HTML 실행
```bash
git clone https://github.com/[your-username]/stdc-twin.git
cd stdc-twin
# docs/index.html 을 브라우저로 열기
open docs/index.html        # macOS
start docs/index.html       # Windows
xdg-open docs/index.html    # Linux
```

### 방법 3 — Streamlit 앱 실행 (Python)
```bash
pip install streamlit plotly pandas
streamlit run streamlit_app/app.py
```

---

## 📁 파일 구조

```
stdc-twin/
├── docs/
│   └── index.html          # GitHub Pages 배포용 (HTML/JS 시뮬레이터)
├── streamlit_app/
│   ├── app.py              # Streamlit 메인 앱
│   ├── simulation.py       # 센서 시뮬레이션 로직
│   └── requirements.txt    # Python 패키지 목록
├── README.md
└── .github/
    └── workflows/
        └── pages.yml       # GitHub Pages 자동 배포
```

---

## 🧪 시뮬레이션 사용법

1. **화재 발생** 버튼 클릭 (아크형 또는 열폭주형 선택)
2. 센서 값 급등 및 화재 유형 자동 분류 확인
3. **자동 대응 시작** 클릭 → 격리·소화·복구 단계 진행 관찰
4. 구획도의 개별 랙 클릭 → 상세 센서값 및 데이터 위험 점수 확인

---

## 📚 과학적 배경

- **디지털 트윈**: 물리 시설을 소프트웨어로 동일하게 모델링하여 실시간 예측·제어
- **복합 센서 판단**: 단일 센서 오탐 방지를 위해 온도+연기+전류를 종합 판단
- **서비스 의존성 기반 복구**: 인증 서비스가 먼저 복구되어야 이후 서비스가 정상 작동

---

## 👤 제작

- 출품자: [이름]
- 지도교원: [선생님 성함]
- 소속: [학교명]
- 출품 연도: 2025
