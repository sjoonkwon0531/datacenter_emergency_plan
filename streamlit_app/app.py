"""
app.py — S.T DC Streamlit 메인 앱
실행: streamlit run streamlit_app/app.py
"""
import time
import random
import streamlit as st
import plotly.graph_objects as go
import plotly.express as px
import pandas as pd

from simulation import (
    make_racks, tick, SimState, RackState, FireType,
    RECOVERY_SEQUENCE, classify_fire, isolate_fire_zone,
    max_sensor_values
)

# ── 페이지 설정 ───────────────────────────────
st.set_page_config(
    page_title="S.T DC — 데이터센터 디지털 트윈",
    page_icon="🔥",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown("""
<style>
  @import url('https://fonts.googleapis.com/css2?family=Share+Tech+Mono&family=Noto+Sans+KR:wght@400;600&display=swap');
  html, body, [class*="css"] { font-family: 'Noto Sans KR', sans-serif; }
  .mono { font-family: 'Share Tech Mono', monospace; }
  .stButton > button {
    border-radius: 3px;
    font-family: 'Share Tech Mono', monospace;
    font-size: 13px;
    letter-spacing: 1px;
  }
  div[data-testid="stMetricValue"] { font-family: 'Share Tech Mono', monospace; font-size: 28px !important; }
  .phase-done  { color: #00ff9d; font-weight: 600; }
  .phase-active{ color: #00d4ff; font-weight: 700; }
  .phase-fire  { color: #ff3b3b; font-weight: 700; }
  .phase-idle  { color: #4a6a88; }
  .log-info   { color: #00d4ff; }
  .log-warn   { color: #ffaa00; }
  .log-danger { color: #ff3b3b; font-weight: 600; }
  .log-ok     { color: #00ff9d; }
</style>
""", unsafe_allow_html=True)

# ── 세션 상태 초기화 ─────────────────────────
if "racks" not in st.session_state:
    st.session_state.racks = make_racks()
    st.session_state.sim   = SimState()
    st.session_state.sensor_history = {k: [] for k in ["temp","smoke","current","batt_v","risk"]}
    st.session_state.initialized = True

racks = st.session_state.racks
sim   = st.session_state.sim
hist  = st.session_state.sensor_history

PHASE_LABELS = ["MONITOR", "DETECT", "CLASSIFY", "ISOLATE", "SUPPRESS", "RECOVER"]

# ── 헤더 ────────────────────────────────────
col_title, col_phase = st.columns([2, 5])
with col_title:
    st.markdown("## 🏢 S.T DC Digital Twin")
    status_color = "#ff3b3b" if sim.phase in (1,2,3,4) else ("#00ff9d" if sim.phase==5 else "#00d4ff")
    status_text = {0:"정상 운영 중", 1:"화재 감지됨", 2:"유형 분류 중",
                   3:"격리 진행 중", 4:"소화 진행 중", 5:"복구 진행 중"}.get(sim.phase, "")
    st.markdown(f"<span style='color:{status_color};font-family:Share Tech Mono;'>● {status_text}</span>",
                unsafe_allow_html=True)

with col_phase:
    phase_html = ""
    for i, label in enumerate(PHASE_LABELS):
        if i < sim.phase:
            cls = "phase-done"; prefix = "✓ "
        elif i == sim.phase:
            cls = "phase-fire" if sim.fire_type and i in (1,2) else "phase-active"
            prefix = "▶ "
        else:
            cls = "phase-idle"; prefix = ""
        phase_html += f'<span class="{cls}" style="margin-right:20px;">{prefix}{label}</span>'
    st.markdown(f"<div style='margin-top:12px;font-family:Share Tech Mono;font-size:13px;'>{phase_html}</div>",
                unsafe_allow_html=True)

st.divider()

# ── 메인 레이아웃: 3열 ───────────────────────
left, mid, right = st.columns([2, 2, 1.2])

# ════════════════ LEFT: 구획도 + 센서 ════════
with left:
    st.markdown("#### 📡 데이터센터 구획도")

    # Plotly 히트맵으로 구획도 구현
    zone1 = [r for r in racks if r.zone == "Z1"]
    zone2 = [r for r in racks if r.zone == "Z2"]

    def rack_color_val(r: object) -> float:
        return {RackState.NORMAL: 0.2, RackState.ALERT: 0.6,
                RackState.FIRE: 1.0, RackState.ISOLATED: 0.4}.get(r.state, 0.2)

    def make_zone_fig(zone_racks, title):
        rows, cols = 4, 2
        z_vals = [[0.]*cols for _ in range(rows)]
        text   = [[""]  *cols for _ in range(rows)]
        custom = [[None]*cols for _ in range(rows)]
        for r in zone_racks:
            row, col = r.row, r.col
            z_vals[row][col] = rack_color_val(r)
            state_emoji = {"normal":"✅","alert":"⚠️","fire":"🔥","isolated":"🔒"}.get(r.state.value,"")
            text[row][col] = f"{r.id}<br>{state_emoji}<br>{r.temp:.0f}°C"
            custom[row][col] = r.sensor_dict()

        colorscale = [
            [0.0, "#003a22"], [0.21, "#003a22"],
            [0.21, "#3a2200"],[0.61, "#3a2200"],
            [0.61, "#002040"],[0.41, "#002040"],
            [0.99, "#3a0000"],[1.0,  "#ff1111"],
        ]
        fig = go.Figure(go.Heatmap(
            z=z_vals, text=text, texttemplate="%{text}",
            colorscale=colorscale, showscale=False,
            zmin=0, zmax=1,
            hovertemplate=(
                "<b>%{text}</b><br>"
                "온도: %{customdata[2]}°C<br>"
                "연기: %{customdata[3]} ppm<br>"
                "전류: %{customdata[4]} A<br>"
                "위험점수: %{customdata[8]}<extra></extra>"
            ),
            customdata=[[list(c.values()) if c else [] for c in row] for row in custom],
        ))
        fig.update_layout(
            title=dict(text=title, font=dict(family="Share Tech Mono", size=12, color="#00d4ff")),
            margin=dict(l=10, r=10, t=36, b=10),
            height=220,
            paper_bgcolor="#060a0f",
            plot_bgcolor="#060a0f",
            font=dict(color="#c8dff0", family="Share Tech Mono", size=11),
            xaxis=dict(showticklabels=False, showgrid=False),
            yaxis=dict(showticklabels=False, showgrid=False),
        )
        return fig

    c1, c2 = st.columns(2)
    with c1: st.plotly_chart(make_zone_fig(zone1, "서버 A존 (Z1)"), use_container_width=True, key="z1")
    with c2: st.plotly_chart(make_zone_fig(zone2, "서버 B존 (Z2)"), use_container_width=True, key="z2")

    # ── 센서 히스토리 차트 ──
    st.markdown("#### 📊 실시간 센서 트렌드")
    mv = max_sensor_values(racks)
    for key, val in mv.items():
        hist[key].append(val)
        if len(hist[key]) > 60: hist[key].pop(0)
    hist["risk"].append(sim.risk_score)
    if len(hist["risk"]) > 60: hist["risk"].pop(0)

    df = pd.DataFrame({
        "온도(°C)":    hist["temp"],
        "연기(ppm/10)": [v/10 for v in hist["smoke"]],
        "전류(A)":     hist["current"],
        "위험점수":    hist["risk"],
    })

    fig_sensor = go.Figure()
    colors = {"온도(°C)":"#ff6b6b", "연기(ppm/10)":"#ffaa00",
              "전류(A)":"#00d4ff", "위험점수":"#ff3b3b"}
    for col_name in df.columns:
        fig_sensor.add_trace(go.Scatter(
            y=df[col_name], mode="lines", name=col_name,
            line=dict(color=colors[col_name], width=1.5),
        ))
    fig_sensor.add_hline(y=55, line_dash="dot", line_color="rgba(255,170,0,0.4)", annotation_text="경보 임계값")
    fig_sensor.update_layout(
        height=180, margin=dict(l=10,r=10,t=10,b=10),
        paper_bgcolor="#060a0f", plot_bgcolor="#0b1120",
        legend=dict(orientation="h", font=dict(size=10, color="#c8dff0"),
                    bgcolor="rgba(0,0,0,0)"),
        xaxis=dict(showticklabels=False, gridcolor="#1a2d4a"),
        yaxis=dict(gridcolor="#1a2d4a", color="#4a6a88"),
        font=dict(color="#c8dff0"),
    )
    st.plotly_chart(fig_sensor, use_container_width=True, key="sensor_chart")

# ════════════════ MID: 제어 + 복구 ═══════════
with mid:
    st.markdown("#### 🎮 시뮬레이션 제어")

    c_a, c_b = st.columns(2)
    with c_a:
        fire_arc = st.button("⚡ 아크 화재 발생", disabled=(sim.phase > 0), use_container_width=True)
    with c_b:
        fire_th  = st.button("🔋 열폭주 화재 발생", disabled=(sim.phase > 0), use_container_width=True)

    col_auto, col_reset = st.columns(2)
    with col_auto:
        auto_btn = st.button("▶ 자동 대응 시작", disabled=(sim.phase != 2), use_container_width=True)
    with col_reset:
        reset_btn = st.button("↺ 초기화", use_container_width=True)

    # ── 화재 트리거 ──
    if fire_arc or fire_th:
        fire_type = FireType.ARC if fire_arc else FireType.THERMAL
        normals   = [r for r in racks if r.state == RackState.NORMAL]
        if normals:
            target = random.choice(normals)
            target.state   = RackState.FIRE
            target.temp    = 85 + random.uniform(0, 10)
            target.smoke   = 280 + random.uniform(0, 50)
            target.current = 68
            if fire_type == FireType.THERMAL:
                target.batt_v = 38
            sim.fire_type    = fire_type
            sim.fire_rack_id = target.id
            sim.phase        = 1
            sim.logs.insert(0, ("danger", f"[경보] {target.id} 화재 감지!"))
            sim.logs.insert(0, ("warn",   f"화재 유형 분류: {'전기 아크형' if fire_type==FireType.ARC else '배터리 열폭주형'}"))
            sim.phase = 2
        st.rerun()

    if auto_btn and sim.phase == 2:
        # 격리
        msgs = isolate_fire_zone(racks)
        for m in msgs:
            sim.logs.insert(0, ("ok", m))
        sim.risk_score = max(sim.risk_score - 30, 0)
        sim.phase = 3
        sim.logs.insert(0, ("info", "자동 격리 완료 — 소화 시스템 가동"))
        time.sleep(0.5)
        sim.phase = 4
        sim.risk_score = max(sim.risk_score - 20, 0)
        sim.logs.insert(0, ("info", f"소화제 방사: {'할로겐화물' if sim.fire_type==FireType.ARC else 'CO₂+냉각수'}"))
        time.sleep(0.5)
        sim.phase = 5
        sim.logs.insert(0, ("ok", "복구 우선순위 생성 완료"))
        st.rerun()

    if reset_btn:
        st.session_state.racks = make_racks()
        st.session_state.sim   = SimState()
        st.session_state.sensor_history = {k: [] for k in ["temp","smoke","current","batt_v","risk"]}
        st.rerun()

    st.divider()

    # ── 화재 유형 분류 결과 ──
    st.markdown("#### 🔍 화재 유형 분류")
    if sim.fire_type is None:
        st.success("✅ 화재 없음 / NOMINAL")
    elif sim.fire_type == FireType.ARC:
        st.error("⚡ 전기 아크형 화재")
        st.markdown("""
        **UPS/배선 결함에 의한 전기 아크·과열**
        - 권고 ①: 즉각 전원 차단
        - 권고 ②: 할로겐화물 계열 소화제 방사
        - 권고 ③: 배선 교체 확인 후 복구 착수
        """)
    else:
        st.error("🔋 배터리 열폭주형 화재")
        st.markdown("""
        **리튬이온 배터리 열폭주에 의한 연쇄 발화**
        - 권고 ①: 냉각 유지 (물 사용 금지)
        - 권고 ②: 배터리팩 단위 전원 차단
        - 권고 ③: 격리 구획 봉인 후 장기 모니터링
        """)

    st.divider()

    # ── 복구 우선순위 ──
    st.markdown("#### 🔄 복구 우선순위")
    if sim.phase < 5:
        st.caption("화재 발생 후 복구 단계에서 자동 생성됩니다")
    else:
        for i, item in enumerate(RECOVERY_SEQUENCE):
            if i < sim.recover_step:
                st.markdown(f"✅ ~~{i+1}. {item['name']}~~")
            elif i == sim.recover_step:
                st.markdown(f"**▶ {i+1}. {item['name']}** — `{item['dep']}`")
                if st.button(f"완료 처리", key=f"rec_{i}"):
                    sim.recover_step += 1
                    sim.risk_score = max(sim.risk_score - 15, 0)
                    sim.logs.insert(0, ("ok", f"복구 완료: {item['name']}"))
                    if sim.recover_step >= len(RECOVERY_SEQUENCE):
                        sim.logs.insert(0, ("ok", "모든 서비스 복구 완료 — 시스템 정상화"))
                    st.rerun()
            else:
                st.markdown(f"⏳ {i+1}. {item['name']}")

# ════════════════ RIGHT: 위험점수 + 로그 ═════
with right:
    st.markdown("#### 💾 데이터 위험 점수")
    risk = int(sim.risk_score)
    risk_color = "#ff3b3b" if risk >= 70 else ("#ffaa00" if risk >= 40 else "#00ff9d")
    st.markdown(f"""
    <div style='text-align:center;padding:10px;background:#0b1120;border:1px solid #1a2d4a;border-radius:4px;'>
      <div style='font-family:Share Tech Mono;font-size:48px;color:{risk_color};'>{risk}</div>
      <div style='font-family:Share Tech Mono;font-size:12px;color:#4a6a88;'>/ 100</div>
    </div>
    """, unsafe_allow_html=True)
    if risk >= 70:
        st.error("즉시 격리·백업 개시 권고")
    elif risk >= 40:
        st.warning("백업 우선순위 상향 권고")
    else:
        st.success("정상 — 조치 불필요")

    # ── 주요 센서 메트릭 ──
    st.divider()
    st.markdown("#### 📟 센서 요약")
    mv = max_sensor_values(racks)
    st.metric("최고 온도", f"{mv['temp']:.1f} °C",
              delta=f"+{mv['temp']-25:.1f}" if mv['temp']>25 else None,
              delta_color="inverse")
    st.metric("연기 농도 (최대)", f"{mv['smoke']:.0f} ppm")
    st.metric("전류 (최대)", f"{mv['current']:.1f} A")
    st.metric("배터리 전압 (최저)", f"{mv['batt_v']:.1f} V",
              delta=f"{mv['batt_v']-48:.1f}" if mv['batt_v']<48 else None,
              delta_color="inverse")

    # ── 이벤트 로그 ──
    st.divider()
    st.markdown("#### 📋 이벤트 로그")
    if not sim.logs:
        st.caption("이벤트 없음")
    for level, msg in sim.logs[:15]:
        color = {"info":"#00d4ff","warn":"#ffaa00","danger":"#ff3b3b","ok":"#00ff9d"}.get(level,"#c8dff0")
        st.markdown(f"<div style='font-family:Share Tech Mono;font-size:11px;color:{color};padding:2px 0;border-bottom:1px solid #1a2d4a;'>{msg}</div>",
                    unsafe_allow_html=True)

# ── 자동 틱 ──────────────────────────────────
new_logs = tick(racks, sim)
for msg in new_logs:
    sim.logs.insert(0, ("warn", msg))

# 1초마다 자동 새로고침
time.sleep(1)
st.rerun()
