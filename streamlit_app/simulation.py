"""
simulation.py — S.T DC 핵심 시뮬레이션 로직
센서 데이터 생성, 화재 확산, 위험 점수 계산을 담당
"""
import random
import math
from dataclasses import dataclass, field
from typing import Optional
from enum import Enum


class RackState(str, Enum):
    NORMAL   = "normal"
    ALERT    = "alert"
    FIRE     = "fire"
    ISOLATED = "isolated"


class FireType(str, Enum):
    ARC     = "arc"       # 전기 아크형
    THERMAL = "thermal"   # 배터리 열폭주형


@dataclass
class Rack:
    id: str
    zone: str
    row: int
    col: int
    temp: float = 24.0
    smoke: float = 2.0
    current: float = 25.0
    batt_v: float = 48.5
    state: RackState = RackState.NORMAL

    def data_risk_score(self) -> int:
        """데이터 위험 점수 0~100 계산"""
        t_score = max(0, (self.temp - 30) / 60) * 40
        s_score = max(0, (self.smoke - 10) / 490) * 40
        state_bonus = 20 if self.state == RackState.FIRE else 0
        return min(100, int(t_score + s_score + state_bonus))

    def sensor_dict(self) -> dict:
        return {
            "id": self.id,
            "zone": self.zone,
            "temp": round(self.temp, 1),
            "smoke": round(self.smoke, 0),
            "current": round(self.current, 1),
            "batt_v": round(self.batt_v, 1),
            "state": self.state.value,
            "risk": self.data_risk_score(),
        }


@dataclass
class SimState:
    phase: int = 0           # 0~5
    fire_type: Optional[FireType] = None
    fire_rack_id: Optional[str] = None
    risk_score: float = 0.0
    tick: int = 0
    logs: list = field(default_factory=list)
    recover_step: int = 0
    auto_running: bool = False


RECOVERY_SEQUENCE = [
    {"name": "인증 서비스",    "dep": "최우선 — 모든 서비스 의존",   "svc": "AUTH"},
    {"name": "네트워크 코어",  "dep": "인증 복구 이후",              "svc": "NET"},
    {"name": "데이터베이스",   "dep": "네트워크 연결 확인 후",       "svc": "DB"},
    {"name": "애플리케이션",   "dep": "DB 정합성 검증 후",           "svc": "APP"},
    {"name": "공공 민원 포털", "dep": "전체 스택 복구 완료 후",      "svc": "WEB"},
]


def make_racks() -> list[Rack]:
    """16개 랙 초기화 (4×2 × 2존)"""
    racks = []
    for zone_idx in range(2):
        zone_id = f"Z{zone_idx+1}"
        for r in range(4):
            for c in range(2):
                rid = f"R{len(racks)+1:02d}"
                racks.append(Rack(
                    id=rid, zone=zone_id, row=r, col=c,
                    temp=22 + random.uniform(0, 8),
                    smoke=random.uniform(0, 5),
                    current=20 + random.uniform(0, 10),
                    batt_v=48 + random.uniform(0, 2),
                ))
    return racks


def tick(racks: list[Rack], sim: SimState) -> list[str]:
    """1 틱 진행. 반환: 이번 틱에 발생한 새 로그 메시지 리스트"""
    sim.tick += 1
    new_logs = []

    for r in racks:
        if r.state == RackState.NORMAL:
            r.temp    += random.uniform(-0.8, 0.8)
            r.temp     = max(18, min(35, r.temp))
            r.smoke   += random.uniform(-0.5, 0.5)
            r.smoke    = max(0, min(20, r.smoke))
            r.current += random.uniform(-1, 1)
            r.current  = max(15, min(35, r.current))
            r.batt_v  += random.uniform(-0.05, 0.05)
            r.batt_v   = max(47, min(50, r.batt_v))

        elif r.state == RackState.FIRE:
            r.temp  = min(r.temp + 4 + random.uniform(0, 3), 180)
            r.smoke = min(r.smoke + 30 + random.uniform(0, 20), 500)
            r.current = min(r.current + 3, 80)
            if sim.fire_type == FireType.THERMAL:
                r.batt_v = max(r.batt_v - 0.5, 32)
            sim.risk_score = min(sim.risk_score + 2, 100)

            # 확산
            if sim.tick % 8 == 0:
                spread_msg = _try_spread(r, racks)
                if spread_msg:
                    new_logs.append(spread_msg)

        elif r.state == RackState.ALERT:
            r.temp  = min(r.temp + 1, 70)
            r.smoke = min(r.smoke + 5, 150)

        elif r.state == RackState.ISOLATED:
            r.temp  = max(r.temp - 0.5, 22)
            r.smoke = max(r.smoke - 3, 0)

    return new_logs


def _try_spread(source: Rack, racks: list[Rack]) -> Optional[str]:
    nearby = [
        r for r in racks
        if r.id != source.id
        and r.state == RackState.NORMAL
        and abs(r.row - source.row) <= 1
        and r.zone == source.zone
    ]
    if nearby and random.random() < 0.25:
        target = random.choice(nearby)
        target.state = RackState.ALERT
        return f"연기 확산 감지: {target.id} 구역 경보"
    return None


def classify_fire(fire_rack: Rack) -> FireType:
    """센서값 기반 화재 유형 분류"""
    # 열폭주: 배터리 전압 급강하 or 온도 상승률이 극심
    if fire_rack.batt_v < 44 or fire_rack.temp > 100:
        return FireType.THERMAL
    return FireType.ARC


def isolate_fire_zone(racks: list[Rack]) -> list[str]:
    msgs = []
    for r in racks:
        if r.state in (RackState.FIRE, RackState.ALERT):
            r.state = RackState.ISOLATED
            r.temp = max(r.temp - 40, 25)
            r.smoke = max(r.smoke - 200, 5)
            msgs.append(f"{r.id} 격리 완료")
    return msgs


def max_sensor_values(racks: list[Rack]) -> dict:
    return {
        "temp":    max(r.temp for r in racks),
        "smoke":   max(r.smoke for r in racks),
        "current": max(r.current for r in racks),
        "batt_v":  min(r.batt_v for r in racks),
    }
