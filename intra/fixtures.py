"""Synthetic support tickets for the self-contained demonstration."""

CUSTOMERS = (("C-017", "確認信案件"), ("C-023", "活動通知信案件"))
GRANTS = (("agent_a", "C-017"), ("agent_b", "C-023"))
EXAMPLES = ("客戶 C-017 的確認信問題處理到哪了？", "T-093 的活動通知信目前怎麼處理？")

CONFIRMATION = {
    "series": "case-C-017:T-104",
    "customer_id": "C-017",
    "ticket_id": "T-104",
    "title": "訂單確認信交接",
    "prompt": EXAMPLES[0],
    "tags": ["確認信", "訂單信", "T-104", "處理到哪", "待辦", "進度"],
}

SOURCES = (
    {
        **CONFIRMATION,
        "version": 1,
        "state": "published",
        "record_at": "2026-12-08T16:00",
        "body": "客戶尚未收到訂單確認信。客服已確認訂單存在，下一步待重寄確認信。",
        "reference": "工單 T-104 · 12/08 客服紀錄",
    },
    {
        "series": "case-C-023:T-093",
        "customer_id": "C-023",
        "ticket_id": "T-093",
        "version": 1,
        "state": "published",
        "record_at": "2026-12-08T15:20",
        "title": "活動通知信交接",
        "prompt": EXAMPLES[1],
        "tags": ["活動通知", "通知信", "T-093", "進度"],
        "body": "客服已補發活動通知信，客戶確認收到。此件已結案。",
        "reference": "工單 T-093 · 12/08 客服紀錄",
    },
    {
        **CONFIRMATION,
        "version": 2,
        "state": "draft",
        "record_at": "2026-12-09T10:30",
        "body": "客服已重寄訂單確認信，目前等待客戶確認是否收到。下一步是向客戶確認收件情況。",
        "reference": "工單 T-104 · 12/09 客服紀錄",
    },
)
