# Kịch bản quay video demo: Search-o1 và HedgeGate

Tổng thời lượng khoảng **10 phút 30 giây**, gồm 7 cảnh, ba người nói theo đúng phân vai của buổi thuyết trình.
Mỗi cảnh ghi: thời lượng, người nói, thao tác trên màn hình và lời thoại. Lời thoại khoảng 130–140 từ mỗi phút; thời lượng đã tính cả lúc chờ thao tác.

| Cảnh | Nội dung | Người nói | Thời lượng | Số từ |
|---|---|---|---|---|
| 1 | Giới thiệu chương trình demo | Tùng | 1:00 | 136 |
| 2 | Tab 1: Search-o1 từng bước trên vết thật | Tùng | 2:00 | 219 |
| 3 | Tab 4: tìm kiếm và chạy vòng lặp trực tiếp | Ngân | 2:00 | 204 |
| 4 | Tab 5 (E1): kết quả tái hiện | Ngân | 1:00 | 118 |
| 5 | Tab 2: tín hiệu do dự của HedgeGate | Nhung | 1:55 | 231 |
| 6 | Tab 3: HedgeGate trên GPQA | Nhung | 1:20 | 158 |
| 7 | Tab 5 (E2–E4) và kết luận | Nhung | 1:15 | 166 |

---

## Chuẩn bị trước khi quay (không đọc thành lời)

1. Mở chương trình: nháy đúp `chay_demo.bat` (hoặc `python demo/app.py`). Trình duyệt tự mở `http://127.0.0.1:8765`.
2. Máy cần có mạng: Tab 1 (nút "Tìm thử ngay") và Tab 4 gọi thật Wikipedia.
3. Chạy thử Tab 4 một lần trước khi quay (bấm **▶ Chạy** với 1 câu). Lần đầu nạp tokenizer mất vài giây, các lần sau nhanh hơn.
4. Trình duyệt: bật toàn màn hình (F11), thu phóng 110%. Tắt thông báo của Windows, Zalo, Teams.
5. Phần mềm quay: OBS Studio hoặc Xbox Game Bar (Win + G), độ phân giải 1920 × 1080, 30 khung hình/giây. Thu âm bằng tai nghe có micro để giảm tiếng vọng.
6. Phím tắt trong demo: `1`–`5` chuyển tab; ở Tab 1, `Space` phát hoặc tạm dừng, `→` sang bước tiếp, `R` làm lại.
7. Nếu quay từng người riêng: mỗi người quay cảnh của mình, sau đó ghép bằng CapCut hoặc Clipchamp theo thứ tự cảnh.

---

## Cảnh 1 · Giới thiệu (Tùng · 1:00)

**Màn hình:** trang chủ của demo, Tab 1 đang mở. Di chuột lần lượt qua 5 tab trên thanh điều hướng.

**Lời thoại:**
> Kính chào thầy. Đây là chương trình demo của nhóm cho đề tài Search-o1 và hướng phát triển HedgeGate. Chương trình có năm tab, đi theo đúng mạch của báo cáo. Tab một phát lại từng bước các vết suy luận thật mà nhóm đã chạy trên Kaggle với Qwen3-14B. Tab hai và tab ba trình bày tín hiệu do dự của HedgeGate. Tab bốn chạy trực tiếp công cụ tìm kiếm và bộ điều phối của nhóm ngay trên máy tính này. Tab năm tổng hợp kết quả thí nghiệm. Máy tính của nhóm không có GPU NVIDIA, nên mô hình thật chỉ chạy được trên Kaggle. Vì vậy, các vết ở tab một là bản ghi thật từ Kaggle, còn tab bốn chứng minh toàn bộ vòng lặp chạy được trên máy cá nhân.

---

## Cảnh 2 · Search-o1 từng bước (Tùng · 2:00)

**Màn hình:** Tab 1. Chọn câu **Bamboogle · kiểm tra #41** ("What is the political party of the American president who entered into the Paris agreement?"). Bấm **▶ Phát**, tốc độ "vừa".

**Thao tác:**
- Khi khung truy vấn thứ nhất hiện ra, bấm **Tạm dừng** (Space), rồi bấm **Tìm thử ngay trên Wikipedia** để kết quả thật hiện ra ngay dưới truy vấn.
- Bấm **Space** để phát tiếp tới hết. Dừng ở khung so sánh cuối trang.

**Lời thoại:**
> Câu hỏi này cần hai bước tra cứu: tổng thống Mỹ nào đưa nước Mỹ vào Thỏa thuận Paris, rồi tổng thống đó thuộc đảng nào. Đầu tiên, mô hình suy nghĩ trong khối think. Nó nhớ mơ hồ là Obama nhưng chưa chắc. Có một chi tiết nhóm phát hiện khi tái hiện: Qwen3 thường đóng khối suy nghĩ trước, rồi mới viết truy vấn. Truy vấn nằm giữa hai thẻ begin search query và end search query. Gặp thẻ đóng, hệ thống dừng sinh và gửi truy vấn đi tìm.
>
> Em bấm thử tìm lại truy vấn này trên Wikipedia. Kết quả trả về ngay, đây là công cụ tìm kiếm thật.
>
> Tiếp theo là khối màu xanh. Đây không phải nguyên văn trang web, mà là phần tri thức đã được mô-đun Reason-in-Documents đọc và tinh lọc. Chỉ phần này được chèn lại vào chuỗi suy luận. Mô hình tiếp tục với truy vấn thứ hai về đảng phái của Obama, rồi đưa ra đáp án Democratic Party. Ở khung cuối, Search-o1 trả lời đúng. Suy luận trực tiếp chỉ ghi "Democratic" nên bị chấm sai theo cách chấm khớp chính xác của mã gốc. Danh sách bên trái còn hai ví dụ Search-o1 vẫn sai, nhóm giữ lại để demo phản ánh đúng kết quả.

---

## Cảnh 3 · Chạy trực tiếp (Ngân · 2:00)

**Màn hình:** Tab 4.

**Thao tác:**
1. Ô bên trái: giữ truy vấn "A-1 Pictures founded", đánh dấu ô "Lấy đoạn ngữ cảnh", bấm **Tìm**. Mở mục "Phản hồi gốc theo định dạng Bing" trong 2 giây rồi đóng lại.
2. Ô bên phải: chọn **Search-o1**, **Mô hình giả lập**, 1 câu, bấm **▶ Chạy**. Chờ log chạy xong (khoảng 15–20 giây) và vết suy luận hiện ra bên dưới.
3. Chọn **HedgeGate**, bấm **▶ Chạy** lần nữa. Cuộn xuống khung màu cam "HedgeGate chèn câu gợi ý".

**Lời thoại:**
> Cảm ơn Tùng. Ở tab này, mọi thứ chạy trực tiếp trên máy tính của nhóm. Ô bên trái gọi MediaWiki API của Wikipedia. Bing Search API mà bài báo dùng đã ngừng từ tháng tám năm 2025. Nhóm viết một lớp chuyển đổi để kết quả của Wikipedia và Google có đúng định dạng phản hồi của Bing. Nhờ vậy, phần đọc kết quả của mã gốc được giữ nguyên. Đoạn ngữ cảnh bên dưới là phần văn bản quanh đoạn trích, cũng chính là đầu vào của Reason-in-Documents.
>
> Ô bên phải chạy toàn bộ bộ điều phối của nhóm. Vì máy không có GPU, mô hình ở đây là mô hình giả lập, viết theo kịch bản cố định. Các bước còn lại đều chạy thật: tìm kiếm, tải mười trang web, tinh lọc, chèn kết quả và chấm điểm. Log hiện theo thời gian thực. Đáp án của mô hình giả lập không có ý nghĩa; mục đích là cho thấy đường ống hoạt động đầu cuối.
>
> Khi chọn HedgeGate, hệ thống phát hiện đoạn suy luận nhiều từ do dự, chèn câu gợi ý màu cam rồi mở sẵn thẻ truy vấn. Từ đó, vòng lặp đi tiếp như Search-o1.

---

## Cảnh 4 · Kết quả tái hiện (Ngân · 1:00)

**Màn hình:** Tab 5, phần E1 (biểu đồ cột trên cùng). Di chuột qua từng nhóm cột.

**Lời thoại:**
> Đây là kết quả tái hiện trên 50 câu GPQA và 27 câu mỗi bộ hỏi đáp. Cột nhạt là số liệu của bài báo với QwQ-32B, cột đậm là của nhóm với Qwen3-14B. Trên bốn bộ hỏi đáp nhiều bước, Search-o1 hơn suy luận trực tiếp ở cả bốn bộ, cùng chiều với bài báo. Trên GPQA thì ngược lại: suy luận trực tiếp đạt 76 phần trăm, RAG tiêu chuẩn 74, còn Search-o1 chỉ 68. Nguyên nhân khả dĩ nhất là Qwen3 rất ít tự tìm kiếm trên GPQA, chỉ khoảng một phần mười số câu. Mẫu nhỏ nên nhóm chỉ khẳng định được chiều của kết quả. Em xin mời Nhung trình bày phần HedgeGate.

---

## Cảnh 5 · Tín hiệu do dự (Nhung · 1:55)

**Màn hình:** Tab 2.

**Thao tác:**
1. Bấm mẫu **2. Do dự về kiến thức**. Chỉ vào các từ tô màu cam và thanh h_epi của đoạn 2.
2. Bấm mẫu **3. Chỉ phản tư và kiểm tra**. Chỉ vào các từ tô xám và xanh.
3. Quay lại mẫu 2, kéo thanh **Ngưỡng τ** lên khoảng 150 rồi kéo về 36.36.

**Lời thoại:**
> Em cảm ơn Ngân. Ý tưởng của HedgeGate xuất phát từ Hình 1 của bài báo: mô hình dùng rất nhiều từ như perhaps khi thiếu kiến thức, nhưng bài báo không dùng tín hiệu này để quyết định khi nào tìm. Tab này gọi trực tiếp mô-đun HedgeGate của nhóm. Văn bản được chia thành đoạn tại dòng trống. Với mỗi đoạn, hệ thống đếm các cụm từ do dự về kiến thức, như I think, perhaps, I'm not sure, trong cửa sổ hai đoạn gần nhất, rồi quy về số lần trên một nghìn từ.
>
> Ở mẫu thứ hai, đoạn 2 có mật độ 140, vượt ngưỡng 36,36. Đây là ngưỡng hiệu chỉnh trên tập dev của GPQA. Hệ thống dừng ở cuối đoạn và chèn câu gợi ý cùng thẻ mở truy vấn. Đoạn 3 cũng nhiều từ do dự nhưng không kích hoạt lại, vì mới cách lần tìm trước vài chục token, chưa đủ thời gian chờ 600 token.
>
> Mẫu thứ ba chỉ có các từ như wait, verify, double-check. Đây là thói quen tự kiểm tra, không phải dấu hiệu thiếu kiến thức, nên HedgeGate không kích hoạt. Nhóm tách ba lớp từ như vậy để kiểm tra giả thuyết này trong thí nghiệm E2. Khi kéo ngưỡng lên cao, đoạn 2 không còn kích hoạt nữa. Ngưỡng quyết định HedgeGate tìm nhiều hay ít.

---

## Cảnh 6 · HedgeGate trên GPQA (Nhung · 1:20)

**Màn hình:** Tab 3. Bấm câu **#30**, sau đó câu **#27**.

**Lời thoại:**
> Tab này dùng số liệu của 50 lượt HedgeGate thật trên tập kiểm tra GPQA. Theo đề nghị của tác giả bộ dữ liệu, nhóm không hiển thị nội dung câu hỏi. Mỗi cột là một đoạn suy luận, chiều cao là mật độ do dự, đường gạch ngang là ngưỡng τ. Ở câu 30, HedgeGate kích hoạt hai lần tại các đoạn vượt ngưỡng, đánh dấu tam giác đỏ, mô hình còn tự tìm thêm một lần, đánh dấu chấm xanh. Ở câu này, HedgeGate trả lời đúng, còn Search-o1 và suy luận trực tiếp đều sai.
>
> Câu 27 là phản ví dụ. HedgeGate kích hoạt ba lần nhưng vẫn sai, trong khi Search-o1 đúng. Một số cột vượt ngưỡng nhưng không kích hoạt, vì đang trong thời gian chờ hoặc đã dùng hết ba lần. Vùng màu xám ở cuối là phần sau khi mô hình đóng khối suy nghĩ, HedgeGate không can thiệp ở đó.

---

## Cảnh 7 · Kết quả HedgeGate và kết luận (Nhung · 1:15)

**Màn hình:** Tab 5, cuộn xuống E2, E3, E4.

**Lời thoại:**
> Kết quả của HedgeGate gồm ba ý. Thứ nhất, ở E2, mật độ do dự báo trước những lần mô hình tự tìm kiếm trên GPQA với AUROC 0,80, nhưng trên hỏi đáp chỉ 0,54, gần như đoán ngẫu nhiên. Thứ hai, ở thí nghiệm can thiệp E3, ép tìm ở chỗ do dự cao có lợi hơn ép tìm ở chỗ do dự thấp khoảng 6 điểm, nhưng khoảng tin cậy còn chứa 0. Thứ ba, khi chạy thật trên 50 câu GPQA, HedgeGate đạt 72 phần trăm, Search-o1 đạt 68, kích hoạt ngẫu nhiên đạt 64. Kết quả cùng chiều giả thuyết nhưng chưa có ý nghĩa thống kê.
>
> Về kết luận, Search-o1 tái hiện được trên hỏi đáp nhiều bước. Việc tìm đúng chỗ mô hình do dự cho tín hiệu sơ bộ tốt, nhưng cần mẫu lớn hơn để khẳng định. Mã nguồn, báo cáo và chương trình demo này được nộp kèm. Nhóm em xin cảm ơn thầy đã theo dõi.

---

## Phương án dự phòng khi quay

- **Mất mạng:** Tab 1, 2, 3, 5 vẫn chạy bình thường. Bỏ thao tác "Tìm thử ngay" ở cảnh 2. Ở cảnh 3, chỉ nói về nguyên lý và chuyển sang Tab 5.
- **Tab 4 báo lỗi tokenizer:** mở lại chương trình với mạng, chạy một lần để tải tokenizer Qwen3, sau đó quay lại.
- **Muốn chạy mô hình thật:** dùng sổ tay Kaggle trong `kaggle_live/` (xem README), quay màn hình Kaggle như một cảnh phụ khoảng 1 phút.
