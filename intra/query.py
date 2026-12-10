import re
import unicodedata

from . import generation, retrieval

CUSTOMER_CODES = re.compile(r"(?<![a-z0-9])c[\s-]*(\d{3})(?!\d)", re.I)
TICKET_CODES = re.compile(r"(?<![a-z0-9])t[\s-]*(\d{3})(?!\d)", re.I)


def answer_part(question, scope, sources, enabled):
    normalized = unicodedata.normalize("NFKC", question)
    customers = {"C-" + number for number in CUSTOMER_CODES.findall(normalized)}
    tickets = {"T-" + number for number in TICKET_CODES.findall(normalized)}
    if not customers.issubset(scope):
        return generation.render_part(question, None, enabled=False, restricted=True)
    candidates = [
        source for source in sources
        if source["customer_id"] in scope
        and (not customers or source["customer_id"] in customers)
        and (not tickets or source["ticket_id"] in tickets)
    ]
    if len({source["customer_id"] for source in candidates}) > 1:
        return generation.render_part(
            question, None, enabled=False, detail="請加入一組客戶代號或工單編號，方便核對案件。"
        )
    return generation.render_part(question, retrieval.best_source(question, candidates), enabled=enabled)


def evaluate(question, scope, sources, enabled):
    return [answer_part(part, scope, sources, enabled) for part in retrieval.split_questions(question)]
