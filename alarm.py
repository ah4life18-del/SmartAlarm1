# D:\python\alarm.py
from datetime import datetime, timedelta
from models import CycleServer, SleepStage
from typing import Optional

def should_alarm_ring(
    current_time: datetime,
    cycles: list[CycleServer],
    target_wake: datetime,
    window_minutes: int = 30
) -> dict:
    alarm_window_start = target_wake - timedelta(minutes=window_minutes)
    
    if current_time < alarm_window_start:
        return {"ring": False, "reason": "Outside alarm window", "current_stage": None}

    for cycle in cycles:
        for stage in cycle.stages:
            stage_start = datetime.fromisoformat(stage["start"])
            stage_end = datetime.fromisoformat(stage["end"])
            
            if stage_start <= current_time < stage_end:
                current_stage = stage["stage"]
                
                if current_stage == SleepStage.NREM3:
                    return {
                        "ring": False,
                        "reason": "User in deep sleep (NREM3) — waiting for lighter stage",
                        "current_stage": current_stage
                    }
                else:
                    return {
                        "ring": True,
                        "reason": f"User in {current_stage} — ideal wake-up moment!",
                        "current_stage": current_stage
                    }

    return {"ring": False, "reason": "No active stage found", "current_stage": None}