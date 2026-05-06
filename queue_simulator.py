#python/queue_simulator.py
from collections import deque
from datetime import datetime, timedelta
from models import SleepTask, CycleServer, SleepStage
from typing import List, Tuple
import math

# Standard stage durations per cycle (in minutes)
# These shift as cycles progress (REM gets longer, NREM3 shorter)
CYCLE_TEMPLATES = [
    # cycle: [NREM1, NREM2, NREM3, REM]
    [5, 25, 40, 20],   # Cycle 1: heavy deep sleep
    [5, 25, 30, 30],   # Cycle 2
    [5, 30, 20, 35],   # Cycle 3
    [5, 30, 15, 40],   # Cycle 4
    [5, 25, 10, 50],   # Cycle 5: heavy REM
]

def build_cycles(
    cycles_needed: int,
    sleep_start: datetime,
    extra_nrem3_min: float = 0,
    extra_rem_min: float = 0
) -> List[CycleServer]:
    servers = []
    current_time = sleep_start

    for i in range(min(cycles_needed, 5)):
        template = CYCLE_TEMPLATES[i].copy()

        # Distribute extra deep sleep across early cycles
        if extra_nrem3_min > 0 and i < 3:
            bonus = min(extra_nrem3_min / 3, 15)
            template[2] += bonus

        # Distribute extra REM across later cycles
        if extra_rem_min > 0 and i >= 2:
            bonus = min(extra_rem_min / 3, 15)
            template[3] += bonus

        stages = []
        stage_names = [SleepStage.NREM1, SleepStage.NREM2, SleepStage.NREM3, SleepStage.REM]

        for j, (stage, dur) in enumerate(zip(stage_names, template)):
            stage_start = current_time
            stage_end = current_time + timedelta(minutes=dur)
            stages.append({
                "stage": stage,
                "start": stage_start.isoformat(),
                "end": stage_end.isoformat(),
                "duration_minutes": round(dur, 1)
            })
            current_time = stage_end

        cycle_duration = sum(template)
        servers.append(CycleServer(
            cycle_number=i + 1,
            stages=stages,
            total_duration_minutes=round(cycle_duration, 1),
            status="pending"
        ))

    return servers

def compute_alarm_windows(
    cycles: List[CycleServer],
    target_wake: datetime,
    window_minutes: int = 30
) -> List[str]:
    """
    Find all moments inside the alarm window where user is in NREM1, NREM2, or REM.
    These are the 'light sleep' moments — ideal to ring the alarm.
    Avoid NREM3 (deep sleep) at all costs.
    """
    alarm_window_start = target_wake - timedelta(minutes=window_minutes)
    light_stages = {SleepStage.NREM1, SleepStage.NREM2, SleepStage.REM}
    
    optimal_times = []

    for cycle in reversed(cycles):  # check last cycles first
        for stage in cycle.stages:
            if stage["stage"] not in light_stages:
                continue
            stage_start = datetime.fromisoformat(stage["start"])
            stage_end = datetime.fromisoformat(stage["end"])

            # Find overlap with alarm window
            overlap_start = max(stage_start, alarm_window_start)
            overlap_end = min(stage_end, target_wake)

            if overlap_start < overlap_end:
                optimal_times.append(overlap_start.isoformat())

    # Sort by closest to end of sleep (freshest wake)
    optimal_times.sort(reverse=True)
    return optimal_times[:3]  # return top 3 options

def process_task_queue(tasks: List[SleepTask], cycles: List[CycleServer]) -> List[SleepTask]:
    """
    FIFO queue simulation: assign tasks to cycles (servers).
    Tasks that need NREM3 go early; REM tasks go to later cycles.
    """
    queue = deque(sorted(tasks, key=lambda t: t.priority))
    processed = []

    for task in queue:
        # Mark as completed if a matching cycle has the required stage
        for cycle in cycles:
            for stage in cycle.stages:
                if stage["stage"] == task.required_stage:
                    task.completed = True
                    break
            if task.completed:
                break
        processed.append(task)

    return processed

def compute_metrics(tasks: List[SleepTask], cycles: List[CycleServer]) -> dict:
    total_tasks = len(tasks)
    completed = sum(1 for t in tasks if t.completed)
    total_sleep_min = sum(c.total_duration_minutes for c in cycles)
    
    # Average waiting time = time before first relevant stage appears
    nrem3_time = 0
    rem_time = 0
    for c in cycles:
        for s in c.stages:
            if s["stage"] == SleepStage.NREM3:
                nrem3_time += s["duration_minutes"]
            if s["stage"] == SleepStage.REM:
                rem_time += s["duration_minutes"]

    throughput = round(completed / total_tasks * 100, 1) if total_tasks else 0
    server_utilization = round(total_sleep_min / (cycles[-1].total_duration_minutes * len(cycles)) * 100 if cycles else 0, 1)

    return {
        "total_sleep_minutes": round(total_sleep_min, 1),
        "total_sleep_hours": round(total_sleep_min / 60, 2),
        "tasks_completed": completed,
        "tasks_total": total_tasks,
        "throughput_percent": throughput,
        "server_utilization_percent": server_utilization,
        "deep_sleep_minutes": round(nrem3_time, 1),
        "rem_sleep_minutes": round(rem_time, 1),
        "freshness_score": round(throughput * 0.6 + server_utilization * 0.4, 1),
    }