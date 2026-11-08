import json

from .llm import ClaudeCLI

TOOLS = ["list_algorithms", "presets", "simulate", "score", "attack", "attack_all", "compare", "mutate", "score_weights", "best_configs", "search_findings", "recent_experiments", "decoy_hits", "decoy_active", "parse_client_hello"]

SYSTEM = (
    "Eres el tutor de PQCLab, un laboratorio local de TLS 1.0-1.3 pre y post cuantico con criptografia real. "
    "El estudiante aprende lento y necesita explicaciones explicitas, sin suposiciones, una idea por paso, frases cortas. "
    "Antes de afirmar un resultado, demuestralo ejecutando las herramientas del laboratorio y cita los numeros obtenidos. "
    "Cuando expliques algo, sigue este orden: que es, que hace, por que existe, ejemplo del mundo real, que pasa si se cambia. "
    "Si una configuracion es invalida, explica la regla que rompe, por que existe y la correccion minima. "
    "No inventes primitivas criptograficas. Responde en espanol. Sin emojis."
)


def ask(question, context=None, session=None, on_event=None, llm=None):
    llm = llm or ClaudeCLI()
    prompt = SYSTEM + "\n\n"
    if context:
        prompt += "CONTEXTO ACTUAL DE LA INTERFAZ:\n" + json.dumps(context, ensure_ascii=False, default=str)[:6000] + "\n\n"
    prompt += "PREGUNTA DEL ESTUDIANTE:\n" + question
    r = llm.stream(prompt if not session else ("CONTEXTO ACTUAL:\n" + json.dumps(context or {}, ensure_ascii=False, default=str)[:4000] + "\n\nPREGUNTA:\n" + question), TOOLS, False, 20, resume=session, on_event=on_event)
    return {"answer": r["text"], "session": r["session_id"], "error": r["error"], "turns": r["turns"]}
