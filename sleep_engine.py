#python/sleep_engine.py
import math
from models import SmartWatchInput, SleepTask, SleepStage
from typing import List

# ─────────────────────────────────────────────
# CORE EQUATION:
# S_required = S_base + α·P_fatigue + β·M_stress + H_factor
# ─────────────────────────────────────────────

ALPHA = 0.4   # weight for physical fatigue
BETA = 0.35   # weight for mental stress

def compute_physical_fatigue(steps: int, calories: float) -> float:
    """
    Normalize steps (avg ~8000/day) and calories (avg ~2000/day).
    Returns a 0–1 score.
    """
    step_score = min(steps / 15000, 1.0)
    cal_score = min(calories / 3500, 1.0)
    return round((step_score * 0.5 + cal_score * 0.5), 3)

def compute_mental_stress(hrv: float, resting_hr: float) -> float:
    """
    Low HRV = high stress. Normal HRV ~50ms, stressed <30ms.
    High resting HR also signals stress.
    """
    hrv_score = max(0.0, 1.0 - (hrv / 80.0))       # 0ms HRV → score=1.0
    hr_score = min((resting_hr - 55) / 40, 1.0)      # 95+ bpm → score=1.0
    hr_score = max(hr_score, 0.0)
    return round((hrv_score * 0.6 + hr_score * 0.4), 3)

def compute_health_factor(body_temp: float, health_flag: bool) -> float:
    """
    Normal temp ~36.6°C. Fever adds sleep demand.
    """
    if health_flag:
        return 1.5
    if body_temp > 37.5:
        return 1.0
    if body_temp > 37.0:
        return 0.5
    return 0.0

def compute_required_sleep(data: SmartWatchInput) -> dict:
    p_fatigue = compute_physical_fatigue(data.steps, data.calories_burned)
    m_stress = compute_mental_stress(data.hrv, data.resting_hr)
    h_factor = compute_health_factor(data.body_temp, data.health_flag)

    s_required = (
        data.base_sleep_hours
        + ALPHA * p_fatigue * 2.0   # max +0.8h from physical
        + BETA * m_stress * 2.0     # max +0.7h from mental
        + h_factor                  # up to +1.5h from illness
    )

    # Clamp between 5h and 10h
    s_required = round(max(5.0, min(10.0, s_required)), 2)

    return {
        "s_required": s_required,
        "p_fatigue": p_fatigue,
        "m_stress": m_stress,
        "h_factor": h_factor,
        "cycles_needed": math.ceil(s_required / 1.5),  # each cycle = 90 min
    }

def build_sleep_tasks(p_fatigue: float, m_stress: float, h_factor: float) -> List[SleepTask]:
    """
    Build a priority queue of sleep tasks based on the user's data.
    Tasks are like 'customers' in the queuing system.
    """
    tasks = []
    task_id = 1

    # Always: basic restoration
    tasks.append(SleepTask(
        task_id=f"T{task_id:03d}", task_type="basic_restoration",
        required_stage=SleepStage.NREM2, duration_minutes=60, priority=1
    ))
    task_id += 1

    # Physical repair if fatigue is present
    if p_fatigue > 0.2:
        extra_nrem3 = round(20 + p_fatigue * 40)  # 20–60 min extra deep sleep
        tasks.append(SleepTask(
            task_id=f"T{task_id:03d}", task_type="physical_repair",
            required_stage=SleepStage.NREM3, duration_minutes=extra_nrem3, priority=2
        ))
        task_id += 1

    # Memory consolidation (REM) based on stress/study load
    if m_stress > 0.2:
        extra_rem = round(15 + m_stress * 45)  # 15–60 min extra REM
        tasks.append(SleepTask(
            task_id=f"T{task_id:03d}", task_type="memory_consolidation",
            required_stage=SleepStage.REM, duration_minutes=extra_rem, priority=2
        ))
        task_id += 1

    # Stress relief (always REM)
    tasks.append(SleepTask(
        task_id=f"T{task_id:03d}", task_type="stress_relief",
        required_stage=SleepStage.REM, duration_minutes=20, priority=3
    ))
    task_id += 1

    # Immune boost if sick
    if h_factor > 0:
        tasks.append(SleepTask(
            task_id=f"T{task_id:03d}", task_type="immune_boost",
            required_stage=SleepStage.NREM3, duration_minutes=30, priority=1
        ))

    return tasks