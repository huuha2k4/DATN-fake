package com.finance.finance.modules.finai.dto;

import java.util.Set;

/** Public error text for FinAI; business state and diagnostics remain server-side. */
public final class FinAiPublicError {
    private static final String EXPIRED = "Confirmation window expired";
    private static final Set<String> APPROVED = Set.of(
            "Mã yêu cầu FinAI không hợp lệ.",
            "Yêu cầu gửi đến FinAI không hợp lệ.",
            "Hội thoại đã thay đổi hoặc lựa chọn đã hết hạn. Vui lòng tải lại hội thoại.",
            "FinAI trả về phản hồi không hợp lệ.",
            "FinAI chưa xử lý kịp yêu cầu. Vui lòng thử lại.",
            "FinAI đang nhận quá nhiều yêu cầu. Vui lòng thử lại sau.",
            "Hạn mức AI hiện đã hết. Vui lòng thử lại sau khi hạn mức được khôi phục.",
            "Nhà cung cấp AI đang tạm gián đoạn. Vui lòng thử lại sau.",
            "Không thể kết nối đến dịch vụ FinAI lúc này. Vui lòng thử lại sau.",
            "FinAI đang tạm gián đoạn. Vui lòng thử lại sau.",
            "Only a pending action can be cancelled",
            "Action not found",
            "Conversation not found",
            "Budget now overlaps",
            "Danh mục này đã có hạn mức trong kỳ. Bạn có muốn cập nhật hạn mức hiện có không?",
            "Đã tồn tại ngân sách cho khoảng thời gian này",
            "Số dư Ví của em không đủ để đóng góp",
            "Số dư ví của bé không đủ để chi tiêu",
            "Số dư quỹ nhóm không đủ để cấp cho bé",
            "Vui lòng chọn ví cá nhân để trừ tiền nạp cho bé",
            "Số dư ví cá nhân không đủ để nạp cho bé",
            EXPIRED
    );

    private FinAiPublicError() {}

    public static boolean appliesTo(String endpoint) {
        return endpoint != null && (endpoint.equals("/api/v1/finai") || endpoint.startsWith("/api/v1/finai/")
                || endpoint.equals("/api/v1/chat") || endpoint.startsWith("/api/v1/chat/")
                || endpoint.equals("/api/chat") || endpoint.startsWith("/api/chat/"));
    }

    public static String message(int status, String detail) {
        if (detail != null && APPROVED.contains(detail)) return detail;
        return switch (status) {
            case 400, 422 -> "Yêu cầu gửi đến FinAI không hợp lệ.";
            case 401 -> "Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.";
            case 403, 404 -> "Bạn không có quyền thực hiện yêu cầu này.";
            case 409 -> "Không thể thực hiện yêu cầu do xung đột dữ liệu.";
            case 429 -> "FinAI đang nhận quá nhiều yêu cầu. Vui lòng thử lại sau.";
            default -> "FinAI đang tạm gián đoạn. Vui lòng thử lại sau.";
        };
    }

    public static String actionMessage(String storedError) {
        if (storedError == null || APPROVED.contains(storedError)) return storedError;
        return "FinAI chưa thể hoàn tất hành động. Vui lòng kiểm tra lại và thử lại.";
    }
}
