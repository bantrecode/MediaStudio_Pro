"""
Hướng dẫn sử dụng: danh sách chủ đề bên trái, nội dung bên phải.
Nội dung ngắn, đúng với giao diện hiện tại; có mục xử lý sự cố thường gặp.
"""

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QPushButton, QTextBrowser, QListWidget, QListWidgetItem
)
from PySide6.QtCore import Qt
from ui.theme import ThemeManager

TOPICS = [
    ("Bắt đầu nhanh", """
<h2>Bắt đầu nhanh</h2>
<p>MediaStudio gồm bốn công cụ ở thanh bên trái. Thứ tự từ trên xuống dưới cũng là quy trình thường dùng:</p>
<ol>
<li><b>Tải video</b> lấy video từ YouTube, TikTok, Facebook, Instagram, Bilibili...</li>
<li><b>Cắt video</b> giữ lại đoạn cần dùng, hoặc chia thành nhiều phần ngắn.</li>
<li><b>Ghép video</b> nối nhiều clip thành một, có thể thêm nhạc nền.</li>
<li><b>Chuyển đổi &amp; nén</b> đổi định dạng, giảm dung lượng, tách âm thanh.</li>
</ol>
<p>Mọi tác vụ đều đi vào <b>Hàng đợi</b> ở cuối cửa sổ, nơi bạn theo dõi tiến độ, tạm dừng, hủy hoặc thử lại. Bấm vào thanh <b>Hàng đợi</b> để mở rộng.</p>
<p><b>Mẹo:</b> kéo thả file hoặc liên kết thẳng vào cửa sổ. Liên kết sẽ chuyển sang Tải video, file sẽ chuyển sang công cụ phù hợp.</p>
"""),
    ("Tải video", """
<h2>Tải video</h2>
<p>Dán liên kết rồi bấm <b>Đọc thông tin</b> để xem tên, thời lượng và độ phân giải tối đa. Sau đó chọn chất lượng và bấm <b>Thêm vào hàng đợi</b>.</p>
<h3>Chất lượng</h3>
<p>Mức bạn chọn là <i>trần</i>. Nếu video gốc chỉ có 720p thì dù chọn 4K cũng chỉ tải được 720p. Dòng "Tối đa" ở phần thông tin cho biết video gốc có gì.</p>
<h3>Cookie trình duyệt</h3>
<p>Dùng khi YouTube báo cần xác minh, hoặc video giới hạn tuổi / riêng tư. Hãy đăng nhập sẵn vào YouTube trong trình duyệt bạn chọn. Firefox ổn định nhất; với Chrome và Edge nên đóng trình duyệt trước khi tải.</p>
<h3>Nhiều liên kết và playlist</h3>
<p>Tab <b>Nhiều liên kết</b> nhận mỗi dòng một liên kết. Với playlist, tích <b>Tải cả playlist</b>; các video được đánh số và lưu trong một thư mục riêng.</p>
<h3>Cập nhật yt-dlp</h3>
<p>Các trang video thay đổi thường xuyên nên công cụ tải cần cập nhật. Ứng dụng tự kiểm tra khi mở; bạn cũng có thể cập nhật thủ công trong <b>Cài đặt</b>.</p>
"""),
    ("Cắt video", """
<h2>Cắt video</h2>
<p>Mở video, tua tới điểm bắt đầu rồi bấm <b>Đặt đầu</b>, tua tới điểm kết thúc và bấm <b>Đặt cuối</b>. Bấm <b>Xem thử</b> để nghe lại đoạn vừa chọn.</p>
<h3>Hai chế độ cắt</h3>
<ul>
<li><b>Cắt nhanh</b> không mã hóa lại: gần như tức thì, giữ nguyên chất lượng, nhưng chỉ cắt được tại khung khóa nên điểm đầu có thể lệch 0,1 - 1 giây.</li>
<li><b>Cắt chính xác</b> mã hóa lại: đúng từng khung hình, chậm hơn nhưng nhanh nếu có GPU.</li>
</ul>
<h3>Chia nhỏ hàng loạt</h3>
<p>Ở tab <b>Tự động chia nhỏ</b>, chọn độ dài mỗi phần (60 giây cho Shorts/TikTok, 90 giây cho Reels...) rồi bấm <b>Chia đoạn</b>. Danh sách phần được tạo sẵn để bạn kiểm tra trước khi cắt.</p>
"""),
    ("Ghép video", """
<h2>Ghép video</h2>
<p>Thêm từ hai video trở lên, sắp xếp thứ tự bằng nút <b>Lên trên</b> / <b>Xuống dưới</b>. Ứng dụng kiểm tra các clip có cùng định dạng không:</p>
<ul>
<li><b>Tương thích</b>: ghép nhanh không mã hóa lại, không mất chất lượng.</li>
<li><b>Khác nhau</b> (kích thước, tốc độ khung hình, codec, có/không có tiếng): tự mã hóa lại để đồng bộ. Clip không có tiếng được thêm âm thanh im lặng để không bị lệch.</li>
</ul>
<h3>Khi kích thước khác nhau</h3>
<p><b>Letterbox</b> thêm viền đen, giữ nguyên hình. <b>Crop</b> phóng to và cắt phần thừa. <b>Stretch</b> kéo giãn cho vừa khung.</p>
<h3>Nhạc nền</h3>
<p>Tích <b>Lồng nhạc nền</b>, chọn file nhạc và chỉnh âm lượng. Có thể lặp nhạc khi video dài hơn bài hát, hoặc tắt hẳn tiếng gốc để chỉ giữ nhạc nền.</p>
"""),
    ("Chuyển đổi & nén", """
<h2>Chuyển đổi &amp; nén</h2>
<p>Thêm file (hoặc quét cả thư mục), chọn định dạng đích và chế độ:</p>
<ul>
<li><b>Nén thông minh</b>: mã hóa lại với mức CRF bạn chọn. CRF càng thấp càng nét và nặng; 23 là mức cân bằng.</li>
<li><b>Đổi container</b>: chỉ đổi vỏ file (ví dụ MOV sang MP4), không mã hóa lại nên rất nhanh.</li>
<li><b>Cấu hình sẵn</b>: TikTok, YouTube, Zalo / Messenger (dưới 25 MB), Discord (dưới 10 MB).</li>
</ul>
<p>Chọn định dạng âm thanh (MP3, M4A, WAV, FLAC...) để tách tiếng từ video.</p>
<p>WebM dùng codec VP9 và Opus nên chậm hơn MP4 khi nén.</p>
"""),
    ("Xử lý sự cố", """
<h2>Xử lý sự cố</h2>
<h3>YouTube báo "xác minh không phải bot" hoặc cần đăng nhập</h3>
<p>Chọn <b>Cookie trình duyệt</b> ở trang Tải video và thử lại.</p>
<h3>Lỗi 429 hoặc 403</h3>
<p>Bị giới hạn tần suất. Đợi vài phút, hạ <b>Giới hạn tốc độ</b>, hoặc dùng Cookie trình duyệt. Thử cập nhật yt-dlp trong Cài đặt.</p>
<h3>Video tải về thấp hơn mức đã chọn</h3>
<p>Video gốc không có độ phân giải đó. Xem dòng "Tối đa" sau khi bấm Đọc thông tin.</p>
<h3>Mã hóa GPU lỗi</h3>
<p>Ứng dụng tự chuyển sang CPU và chạy lại. Bạn cũng có thể chọn "Chỉ dùng CPU" ở mục Tăng tốc.</p>
<h3>Nút Hủy / Tạm dừng</h3>
<p>Tạm dừng đóng băng tiến trình đang chạy, Hủy kết thúc hẳn và dọn file dở dang của riêng tác vụ đó.</p>
<h3>Báo lỗi cho nhà phát triển</h3>
<p>Ở tác vụ bị lỗi, bấm <b>Sao chép log</b> rồi dán vào tin nhắn. Xuất toàn bộ nhật ký từ tab <b>Nhật ký</b>.</p>
"""),
]


class HelpDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Hướng dẫn sử dụng")
        self.resize(860, 580)
        self.setMinimumSize(720, 460)
        self._setup_ui()

    def _setup_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 14)
        root.setSpacing(12)

        body = QHBoxLayout()
        body.setSpacing(16)

        self.topic_list = QListWidget()
        self.topic_list.setFixedWidth(190)
        self.topic_list.setFrameShape(QListWidget.NoFrame)
        self.topic_list.setStyleSheet("QListWidget { background: transparent; border: none; }"
                                      "QListWidget::item { padding: 8px 10px; border-radius: 6px; }")
        for title, _ in TOPICS:
            self.topic_list.addItem(QListWidgetItem(title))
        body.addWidget(self.topic_list)

        self.browser = QTextBrowser()
        self.browser.setOpenExternalLinks(True)
        self.browser.setFrameShape(QTextBrowser.NoFrame)
        body.addWidget(self.browser, 1)
        root.addLayout(body, 1)

        footer = QHBoxLayout()
        footer.addStretch()
        btn_close = QPushButton("Đóng")
        btn_close.setProperty("class", "btn-secondary")
        btn_close.setMinimumWidth(90)
        btn_close.clicked.connect(self.accept)
        footer.addWidget(btn_close)
        root.addLayout(footer)

        self.topic_list.currentRowChanged.connect(self._show_topic)
        self.topic_list.setCurrentRow(0)

    def _show_topic(self, row: int):
        if row < 0:
            return
        t = ThemeManager.get_instance().get_tokens()
        css = (
            f"body {{ color: {t['text_main']}; font-size: 13px; line-height: 150%; }}"
            f"h2 {{ font-size: 19px; font-weight: 600; margin: 0 0 8px 0; }}"
            f"h3 {{ font-size: 13px; font-weight: 600; margin: 16px 0 2px 0; color: {t['text_main']}; }}"
            f"p, li {{ color: {t['text_secondary']}; }}"
            f"li {{ margin-bottom: 4px; }}"
            f"b {{ color: {t['text_main']}; }}"
        )
        self.browser.setHtml(f"<style>{css}</style>{TOPICS[row][1]}")
