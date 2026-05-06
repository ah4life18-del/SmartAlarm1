#python/main.py
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from datetime import datetime
import asyncio
import json

from models import SmartWatchInput, SimulationResult
from sleep_engine import compute_required_sleep, build_sleep_tasks
from queue_simulator import build_cycles, compute_alarm_windows, process_task_queue, compute_metrics
from alarm import should_alarm_ring

app = FastAPI(title="Smart Sleep Queue API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.post("/api/simulate", response_model=SimulationResult)
async def simulate_sleep(data: SmartWatchInput):
    # 1. Compute required sleep
    sleep_calc = compute_required_sleep(data)

    # 2. Parse times
    today = datetime.today().date()
    sleep_start = datetime.strptime(f"{today} {data.sleep_start_time}", "%Y-%m-%d %H:%M")
    target_wake = datetime.strptime(f"{today} {data.target_wake_time}", "%Y-%m-%d %H:%M")
    if target_wake <= sleep_start:
        from datetime import timedelta
        target_wake += timedelta(days=1)

    # 3. Build task queue (customers)
    tasks = build_sleep_tasks(
        sleep_calc["p_fatigue"],
        sleep_calc["m_stress"],
        sleep_calc["h_factor"]
    )

    # 4. Build cycle servers
    extra_nrem3 = sum(t.duration_minutes for t in tasks if t.required_stage.value == "NREM3")
    extra_rem = sum(t.duration_minutes for t in tasks if t.required_stage.value == "REM")
    
    cycles = build_cycles(
        sleep_calc["cycles_needed"],
        sleep_start,
        extra_nrem3_min=extra_nrem3,
        extra_rem_min=extra_rem
    )

    # 5. Process queue through servers
    processed_tasks = process_task_queue(tasks, cycles)

    # 6. Find optimal alarm windows
    alarm_windows = compute_alarm_windows(cycles, target_wake)

    # 7. Compute performance metrics
    metrics = compute_metrics(processed_tasks, cycles)

    return SimulationResult(
        required_sleep_hours=sleep_calc["s_required"],
        cycles_needed=sleep_calc["cycles_needed"],
        task_queue=processed_tasks,
        cycle_servers=cycles,
        optimal_alarm_windows=alarm_windows,
        metrics=metrics
    )


@app.websocket("/ws/live-simulation")
async def live_simulation(websocket: WebSocket):
    """
    Streams the simulation cycle-by-cycle in real time.
    Used to animate the queue visualizer on the frontend.
    """
    await websocket.accept()
    try:
        raw = await websocket.receive_text()
        data = SmartWatchInput(**json.loads(raw))

        sleep_calc = compute_required_sleep(data)
        today = datetime.today().date()
        sleep_start = datetime.strptime(f"{today} {data.sleep_start_time}", "%Y-%m-%d %H:%M")
        target_wake = datetime.strptime(f"{today} {data.target_wake_time}", "%Y-%m-%d %H:%M")
        if target_wake <= sleep_start:
            from datetime import timedelta
            target_wake += timedelta(days=1)

        tasks = build_sleep_tasks(sleep_calc["p_fatigue"], sleep_calc["m_stress"], sleep_calc["h_factor"])
        cycles = build_cycles(sleep_calc["cycles_needed"], sleep_start)

        for cycle in cycles:
            cycle_data = cycle.dict()
            cycle_data["status"] = "active"
            await websocket.send_json({"type": "cycle_update", "data": cycle_data})
            await asyncio.sleep(1.5)  # simulate real-time (speed up in demo)

        await websocket.send_json({"type": "simulation_complete", "data": {
            "optimal_alarm_windows": compute_alarm_windows(cycles, target_wake),
            "metrics": compute_metrics(tasks, cycles)
        }})

    except WebSocketDisconnect:
        pass


@app.get("/api/health")
async def health():
    return {"status": "ok", "service": "Smart Sleep Queue API"}