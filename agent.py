"""Agente ReAct (Reason + Act) para Jarvis."""

from __future__ import annotations

import time
from dataclasses import dataclass, field

import config
import llm
import actions
import tts


# Acciones "primarias": lanzan/cumplen la peticion principal del usuario.
PRIMARY_ACTIONS = {
    "open_app", "open_url", "open_steam_game", "play_youtube",
    "search_youtube", "search_web", "open_folder", "screenshot",
    "lock", "shutdown", "volume", "media",
}

# Acciones de busqueda (suelen usarse erroneamente como "verificacion").
SEARCH_ACTIONS = {"search_web", "search_youtube"}

# Tope de acciones primarias OK por tarea. La gran mayoria de peticiones
# requieren 1 (ej. "abre X") o 2 (ej. "captura y abre carpeta"). Mas que
# eso es casi siempre divagacion del modelo.
MAX_PRIMARY_OK = 2


@dataclass
class StepRecord:
    step: int
    thought: str
    action: str
    params: dict
    ok: bool
    result: str

    def to_dict(self):
        return {
            "step": self.step,
            "thought": self.thought,
            "action": self.action,
            "params": self.params,
            "ok": self.ok,
            "result": self.result[:600],
        }


@dataclass
class AgentResult:
    reply: str
    steps: list = field(default_factory=list)
    completed: bool = False


def _already_done_ok(action, params, history):
    for s in history:
        if s.action == action and s.params == params and s.ok:
            return True
    return False


def _primary_ok_count(history):
    return sum(1 for s in history if s.ok and s.action in PRIMARY_ACTIONS)


def _had_successful_primary(history):
    return any(s.ok and s.action in PRIMARY_ACTIONS for s in history)


def run(user_request, max_steps=6, on_log=None, on_progress=None):
    history = []
    final_reply = ""
    completed = False

    def log(prefix, msg):
        if on_log:
            on_log(prefix, msg)
        else:
            print(f"[agent] {prefix}: {msg}")

    for step in range(max_steps):
        t0 = time.time()
        plan = llm.plan_step(user_request, [s.to_dict() for s in history])
        dt = time.time() - t0

        thought = plan.get("thought", "")
        action = plan.get("action", "finish")
        params = plan.get("params", {}) or {}
        say = plan.get("say", "") or ""
        done = bool(plan.get("done", False))
        reply = plan.get("reply", "") or ""

        log("plan", f"#{step} ({dt:.1f}s) [{action}] {thought}")

        # ¿Terminó voluntariamente?
        if done or action in ("finish", "respond"):
            if say:
                tts.speak_async(say)
            final_reply = reply or "Listo"
            completed = True
            log("fin", final_reply)
            break

        # Cortocircuito 1: misma accion+params ya exitosa.
        if (
            action in PRIMARY_ACTIONS
            and _already_done_ok(action, params, history)
        ):
            log("dup", f"accion {action} ya ejecutada con exito, finalizando")
            prev = next(
                (s for s in reversed(history)
                 if s.action == action and s.params == params and s.ok),
                None,
            )
            final_reply = reply or (
                f"Ya lo hice: {prev.result[:80]}" if prev else "Ya estaba hecho"
            )
            completed = True
            break

        # Cortocircuito 2: verificacion falsa (search tras accion primaria).
        if (
            action in SEARCH_ACTIONS
            and _had_successful_primary(history)
        ):
            log("drift", f"bloqueando {action} (verificacion innecesaria)")
            prev = history[-1] if history else None
            final_reply = reply or (
                f"Listo: {prev.result[:80]}" if prev else "Listo"
            )
            completed = True
            break

        # Cortocircuito 3: ya ejecutaste suficientes acciones primarias.
        if (
            action in PRIMARY_ACTIONS
            and _primary_ok_count(history) >= MAX_PRIMARY_OK
        ):
            log("excess", f"{_primary_ok_count(history)} acciones primarias ya OK, basta")
            prev = history[-1] if history else None
            final_reply = reply or (
                f"Listo: {prev.result[:80]}" if prev else "Listo"
            )
            completed = True
            break

        # Confirmación para acciones peligrosas.
        if (
            config.REQUIRE_CONFIRMATION
            and action in config.DANGEROUS_ACTIONS
        ):
            tts.speak(f"Confirmas ejecutar {action}? Di si para continuar.")
            ans = actions._ask_user("Confirmas? (si/no)")[1].lower()
            if "si" not in ans and "sí" not in ans:
                history.append(StepRecord(
                    step=step, thought=thought, action=action,
                    params=params, ok=False,
                    result="usuario cancelo la accion",
                ))
                final_reply = "Cancelado por el usuario"
                break

        if say:
            tts.speak_async(say)
            if on_progress:
                on_progress(say)

        # Ejecutar
        ok, result = actions.execute(action, params)
        log("obs", f"ok={ok}  {result[:120]}")

        history.append(StepRecord(
            step=step, thought=thought, action=action,
            params=params, ok=ok, result=result,
        ))

        # 2 pasos idénticos consecutivos -> abortar.
        if len(history) >= 2:
            last2 = history[-2:]
            if (
                last2[0].action == last2[1].action
                and last2[0].params == last2[1].params
            ):
                final_reply = "Detecté que me estaba repitiendo, paro aquí."
                log("loop", "abortando por repeticion")
                break
    else:
        log("fin", "tope de pasos alcanzado")
        final_reply = final_reply or "Termine con el limite de pasos"

    return AgentResult(reply=final_reply, steps=history, completed=completed)
