#python/models.py
from pydantic import BaseModel
from typing import List, Optional
from enum import Enum

class SleepStage(str, Enum):
    AWAKE = "AWAKE"
    NREM1 = "NREM1"
    NREM2 = "NREM2"
    NREM3 = "NREM3"
    REM = "REM"

class SmartWatchInput(BaseModel):
    steps: int                        # daily steps
    calories_burned: float            # kcal
    hrv: float                        # heart rate variability (ms)
    resting_hr: float                 # bpm
    body_temp: float                  # celsius
    base_sleep_hours: float = 7.0     # user's usual sleep
    target_wake_time: str             # "07:00"
    sleep_start_time: str             # "23:00"
    health_flag: bool = False         # sick or not

class SleepTask(BaseModel):
    task_id: str
    task_type: str                    # "physical_repair", "memory_consolidation", "stress_relief", "immune_boost"
    required_stage: SleepStage
    duration_minutes: float
    priority: int                     # 1 = highest
    completed: bool = False

class CycleServer(BaseModel):
    cycle_number: int
    stages: List[dict]
    total_duration_minutes: float
    status: str                       # "pending", "active", "completed"

class SimulationResult(BaseModel):
    required_sleep_hours: float
    cycles_needed: int
    task_queue: List[SleepTask]
    cycle_servers: List[CycleServer]
    optimal_alarm_windows: List[str]  # list of ISO times
    metrics: dict