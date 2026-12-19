"""Finite non-personal templates for publication from the casual route."""

TEMPLATES = {
    "allocation": "Có thể chia theo quy tắc 50/30/20.",
    "emergency": "Đây là tiền dành cho việc bất ngờ.",
    "interest": "Tiền lãi tiếp tục sinh lãi.",
    "budget": "Bạn có thể lên kế hoạch chi tiêu.",
    "saving": ("Bạn có thể xác định số tiền cần đạt và thời hạn, rồi chia thành các khoản góp định kỳ. "
               "Nên giữ một phần cho chi phí thiết yếu và quỹ dự phòng."),
    "debt": ("Bạn có thể liệt kê số tiền, lãi suất và kỳ hạn của từng khoản nợ. "
             "Sau khi dành đủ chi phí thiết yếu, hãy cân nhắc ưu tiên khoản có lãi suất cao."),
    "liquidity": ("Bạn có thể tách tiền cần dùng trong ngắn hạn khỏi tiền dành cho mục tiêu dài hạn. "
                  "Hãy kiểm tra điều kiện rút tiền trước khi chọn nơi giữ tiền."),
    "social": "Mình vẫn sẵn sàng hỗ trợ bạn.",
}


def render_general(question: str, reason: str, template: str) -> str:
    from finai.security.finai_read_safety import folded

    if reason == "social":
        return TEMPLATES["social"]
    if reason == "capability":
        if question.strip().lower().startswith(("what", "how")):
            return "I can explain personal finance and prepare Finora proposals. Any change needs your confirmation in Finora."
        return ("Mình có thể giải thích các khái niệm tài chính và chuẩn bị đề xuất trong Finora. "
                "Mọi thay đổi cần bạn xác nhận.")
    match = next((key for term, key in (
        ("50/30/20", "allocation"), ("quy du phong", "emergency"), ("lai kep", "interest"), ("ngan sach", "budget"),
    ) if term in folded(question)), None)
    if match:
        return TEMPLATES[match]
    selection = template.strip()
    if selection in TEMPLATES and selection != "social":
        return TEMPLATES[selection]
    return ("Mình có thể giải thích khái niệm hoặc cùng bạn lập kế hoạch từ các thông tin bạn cung cấp. "
            "Bạn muốn tìm hiểu phần nào?")
