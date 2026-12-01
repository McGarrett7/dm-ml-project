# Kịch bản quay video demo: Search-o1 và HedgeGate

Một người trình bày, 9 cảnh đi theo đúng 8 bước trên thanh bên trái của demo.
Tổng thời lượng khoảng **19 phút**, tính cả lúc chờ máy chạy. Thời lượng ước tính theo số từ của lời thoại, ở tốc độ khoảng 140 từ mỗi phút.

**Cách đọc kịch bản**

- **Thao tác** là việc làm trên màn hình.
- Khối có vạch bên trái là lời thoại. Mỗi dòng là một câu hoặc một ý ngắn. Đọc hết một dòng thì ngắt nhẹ.
- Dòng bắt đầu bằng *[Nếu …]* là lời thoại theo nhánh. Chỉ đọc nhánh khớp với màn hình.
- Lời thoại đi theo đúng thứ tự các khung trên màn hình. Khi cuộn qua khung viền xanh lá ("Vì sao chúng em làm như vậy") hoặc viền cam ("Điều chúng em gặp khi chạy"), dừng khoảng 2 giây để người xem kịp đọc.
- Mọi con số trong lời thoại trùng với số hiện trên màn hình và số trong báo cáo.

---

## Chuẩn bị trước khi quay

1. Nháy đúp `demo/chay_demo.bat`. Trình duyệt mở tại `http://127.0.0.1:8765`.
2. Góc trên bên phải phải hiện "Đã nối với mã nguồn".
3. Bấm thử một nút "Tái hiện" bất kỳ. Nếu báo thiếu thư viện, chạy demo bằng môi trường có pandas và scikit-learn (xem `demo/README.md`).
4. Mở trình duyệt toàn màn hình, thu phóng 100–110%. Tắt thông báo của hệ điều hành.
5. Cảnh 8 cần mạng để gọi Wikipedia.
6. Nút "Hiệu chỉnh lại τ" chạy khoảng 35 giây. Lời thoại của cảnh 4 được viết để nói trong lúc chờ.
7. Phím ← và → chuyển giữa các bước khi con trỏ không nằm trong ô nhập.

### Câu kiểm tra ngẫu nhiên lấy ở đâu

Demo có sẵn ba nút bốc ngẫu nhiên. Máy chọn đều, không đặt seed, nên mỗi lần bấm cho một câu khác.

| Bước | Nút | Bốc từ đâu |
|---|---|---|
| E1 | **Bốc ngẫu nhiên** | 108 câu kiểm tra của bốn bộ hỏi đáp (27 câu đầu mỗi bộ, đúng các câu đã chấm ở E1), kèm vết suy luận thật chạy trên Kaggle |
| E4 | **Bốc ngẫu nhiên** | 50 câu GPQA kiểm tra, chỉ hiện số liệu |
| Chạy thử | **Câu kiểm tra ngẫu nhiên** | 108 câu như ở E1; điền sẵn câu hỏi, đáp án, kèm câu trả lời thật của mô hình trên Kaggle |

Dữ liệu gốc của các câu kiểm tra:

- Câu hỏi và đáp án: `Code/search_01_develop/data/QA_Datasets/<bộ>.json`.
- Mã các câu thuộc tập kiểm tra: `Code/search_01_develop/data/splits/<bộ>_test.json`. Các câu đã chấm là 27 câu đầu theo thứ tự trong tệp dữ liệu.
- Bản gom sẵn 108 câu kèm vết suy luận: `demo/data/traces.json` (sinh lại bằng `python demo/tools/build_data.py`).
- Sổ tay Kaggle `demo/kaggle_live/SearchO1_HedgeGate_live.ipynb` có ô số 6 bốc ngẫu nhiên từ đúng 108 câu này, để chạy với mô hình thật.

Danh sách dự phòng, bốc trước bằng `random.Random(2026)`. Chọn lại trong ô "hoặc tự chọn một câu" của demo, hoặc dán vào bước Chạy thử khi có máy chủ vLLM:

| Bộ | Câu | Mã | Câu hỏi | Đáp án |
|---|---|---|---|---|
| Bamboogle | 16/27 | 27 | What is the third letter of the top level domain of the military? | l |
| HotpotQA | 14/27 | 103 | Where is the stadium at which 1964 Georgia Tech Yellow Jackets football team played their home game located? | North Avenue at Techwood Drive |
| 2WikiMultihopQA | 11/27 | 66 | Who is the father-in-law of Sophia Of Wittelsbach? | Louis II, Landgrave of Thuringia |
| 2WikiMultihopQA | 12/27 | 72 | Are both Nikolsk Airport and Svobodny Airport located in the same country? | yes |
| GPQA | 8/50 | 14 | (không in câu hỏi GPQA) | |
| GPQA | 21/50 | 32 | (không in câu hỏi GPQA) | |

Khi dùng câu dự phòng, nói: "Câu này em đã bốc ngẫu nhiên từ trước, bằng seed 2026."

### Nguyên tắc khi bốc ngẫu nhiên

- Đọc kết quả đúng như màn hình, kể cả khi mô hình trả lời sai.
- Nếu cần bốc lại, ví dụ câu vừa bốc không có lần tìm nào, nói rõ lý do trước khi bấm lần nữa.

---

## Cảnh 1 · Mở đầu và tổng quan (khoảng 1 phút 30 giây)
**Thao tác:** mở bước 0 "Tổng quan".

> Em chào thầy ạ. Em xin trình bày phần demo tái hiện thí nghiệm của đề tài Search-o1 và HedgeGate.
>
> Đề tài có hai phần. Phần thứ nhất tái hiện Search-o1 với mô hình nền nhỏ hơn và công cụ tìm kiếm khác bài báo. Đây là thí nghiệm E1.
>
> Phần thứ hai là HedgeGate, hướng phát triển chúng em đề xuất. Khi mô hình viết nhiều từ do dự, hệ thống nhắc mô hình đi tìm kiếm. HedgeGate được kiểm chứng qua ba thí nghiệm E2, E3 và E4.
>
> Chúng em không huấn luyện lại mô hình ngôn ngữ. Phần học từ dữ liệu chỉ gồm hiệu chỉnh một ngưỡng τ và huấn luyện một bộ cổng hồi quy logistic nhỏ.

**Thao tác:** cuộn tới khung "Tránh quá khớp".

> Để tránh quá khớp, mọi lựa chọn đều làm trên tập dev. Tập kiểm tra chỉ được chạy sau khi mọi ngưỡng đã cố định. Giả thuyết cùng tiêu chí thành công cũng được viết ra từ trước.
>
> Trong demo cũng vậy: các câu ví dụ đều do máy bốc ngẫu nhiên từ tập kiểm tra, em không chọn trước.
>
> Nút "Tái hiện" ở mỗi bước chạy lại mã phân tích trên bản ghi thật từ Kaggle, rồi so từng con số với báo cáo.

---

## Cảnh 2 · Thiết lập chung (khoảng 3 phút)
**Thao tác:** bấm "Thiết lập chung →". Dừng ở bảng "Mô hình và phần cứng".

> Mô hình nền là Qwen3-14B bản AWQ, ở chế độ suy nghĩ, thay cho QwQ-32B của bài báo.
>
> Chúng em chạy thử ba cỡ 4B, 8B, 14B trên 12 câu GPQA cùng 12 câu Bamboogle của tập dev. Bản 14B được chọn vì đây là cỡ gần QwQ-32B nhất mà hai GPU T4 của Kaggle còn chạy được.
>
> Chúng em không chọn theo độ chính xác, vì trên 12 câu, lệch một câu đã là 8.3 điểm. Mô hình chạy trên vLLM, chia trên hai GPU, ngữ cảnh tối đa 32 768 token.

**Thao tác:** cuộn qua bảng "Tham số sinh" và "Tìm kiếm và đọc trang".

> Tham số sinh giữ như bài báo: nhiệt độ 0.7, top-p 0.8, top-k 20, hệ số phạt lặp 1.05, tối đa 20 480 token mỗi câu.
>
> Qwen3 khuyến nghị bộ tham số khác, nhưng nguyên tắc của chúng em là chỉ đổi những gì bắt buộc phải đổi.
>
> Thứ bắt buộc phải đổi là công cụ tìm kiếm, vì Bing Search API đã ngừng từ tháng 8 năm 2025. GPQA dùng Google qua Serper. Bốn bộ hỏi đáp dùng Wikipedia, vì miễn phí, lại là nguồn đáp án của HotpotQA và 2WikiMultihopQA.
>
> Mỗi lần tìm lấy 10 tài liệu, tối đa 5 lần mỗi câu với GPQA, 10 lần với hỏi đáp. Reason-in-Documents do chính mô hình nền đảm nhận, viết tối đa 8 192 token.

**Thao tác:** cuộn tới bảng "Dữ liệu và thống kê".

> GPQA được chia phân tầng theo lĩnh vực thành 49 câu dev, 149 câu kiểm tra. Mỗi bộ hỏi đáp có 20 câu dev, 80 câu kiểm tra, rút ngẫu nhiên từ tập gốc.
>
> Do hạn nộp cùng hạn mức GPU, phần kiểm tra chỉ chạy 50 câu GPQA, 27 câu mỗi bộ hỏi đáp.
>
> Vì mẫu nhỏ, mọi so sánh đều ghép cặp theo câu hỏi, kèm khoảng tin cậy bootstrap, kiểm định McNemar, hiệu chỉnh Holm.

**Thao tác:** cuộn tới khung "Điều chúng em gặp khi chạy". Dừng khoảng 2 giây.

> Mã gốc sinh theo batch, mỗi lượt phải chờ chuỗi chậm nhất. Chúng em viết lại thành bộ điều phối bất đồng bộ. Nhờ đó GPU không phải chờ, HedgeGate cũng chèn được gợi ý giữa lúc sinh.
>
> Khi chạy thử, Wikipedia từ chối các yêu cầu gửi quá dày, chúng em phải sửa trước khi chạy E1.
>
> Các job chạy song song trên nhiều tài khoản Kaggle. Tính cả chạy thử, tổng cộng 26.3 giờ trên hai GPU T4.

**Thao tác:** cuộn tới khung lệnh Kaggle.

> Khung cuối là lệnh chạy lại từng job trên Kaggle. Phần này cần GPU nên không chạy trên máy cá nhân.

---

## Cảnh 3 · E1, tái hiện Search-o1 (khoảng 3 phút)
**Thao tác:** mở bước 2 "E1". Dừng ở "Cách làm".

> E1 so sánh ba cách trên cùng câu hỏi, cùng mô hình. Suy luận trực tiếp không tìm kiếm. RAG tiêu chuẩn tìm một lần bằng chính câu hỏi. Search-o1 để mô hình tự quyết định khi nào tìm.

**Thao tác:** cuộn qua khung "Vì sao chúng em làm như vậy".

> Tiêu chí thành công được cố định từ trước. Search-o1 phải hơn suy luận trực tiếp ở cả bốn bộ hỏi đáp. Trên GPQA, nó phải hơn cả hai cách còn lại.
>
> Vì mô hình, công cụ, cỡ mẫu đều khác bài báo, chúng em so chiều của hiệu, không so giá trị tuyệt đối. RAgent không được chạy, để giới hạn chi phí.

**Thao tác:** cuộn tới khung "Điều chúng em gặp khi chạy".

> Bản cài đặt đầu tiên chèn nhầm token kết thúc lượt vào khối kết quả tìm kiếm. Chúng em phát hiện khi rà soát mã, sửa rồi chạy lại toàn bộ Search-o1. Các lượt lỗi không được dùng.

**Thao tác:** bấm **Tái hiện E1**. Chờ khoảng 3 giây.

> Cả 18 số vừa tính đều trùng với báo cáo.
>
> Trên bốn bộ hỏi đáp, Search-o1 hơn suy luận trực tiếp, cùng chiều bài báo. HotpotQA và 2WikiMultihopQA tăng từ 22.2 lên 44.4, MuSiQue từ 3.7 lên 33.3, Bamboogle từ 37.0 lên 44.4.
>
> Tuy vậy, sau hiệu chỉnh Holm cho bảy phép so sánh, chưa hiệu nào có ý nghĩa thống kê. Gần nhất là MuSiQue, với p bằng 0.055.
>
> Trên GPQA thì ngược lại: suy luận trực tiếp đạt 76, RAG tiêu chuẩn 74, Search-o1 chỉ 68. Khoảng tin cậy của hiệu từ âm 22 đến cộng 6, nên chưa thể nói Search-o1 kém hơn.
>
> Trên GPQA, chỉ 10 phần trăm số câu có truy vấn. Mô hình rất ít khi tự tìm. Quan sát này dẫn chúng em tới HedgeGate.

**Thao tác:** cuộn xuống khung "Xem chuỗi suy luận…". Bấm **Bốc ngẫu nhiên**.

> Em bấm "Bốc ngẫu nhiên". Máy chọn đều một câu trong 108 câu kiểm tra, em không chọn trước. Nếu chỉ trình bày câu chạy tốt, demo sẽ đẹp hơn thực tế.
>
> Câu vừa bốc là … *(đọc dòng xanh trên màn hình, rồi đọc câu hỏi)*.

**Thao tác:** bấm **Bước tiếp** hai, ba lần, rồi bấm **Hiện hết**.

> *[Nếu có khung "Mô hình tự viết truy vấn"]* Mô hình tự viết truy vấn. Hệ thống tìm trên Wikipedia, cho Reason-in-Documents tinh lọc, rồi chèn kết quả vào chuỗi suy luận.
>
> *[Nếu không có lần tìm nào]* Ở câu này, mô hình trả lời luôn mà không tìm, có 15 trên 108 câu như vậy. Em bốc thêm một câu để thầy xem vòng tìm kiếm.

**Thao tác:** đọc dòng kết luận cuối khung, rồi đọc nhánh khớp với màn hình.

> *[Nếu Search-o1 đúng, suy luận trực tiếp sai]* Có tìm kiếm thì đúng, không tìm thì sai. Có 25 trên 108 câu như vậy.
>
> *[Nếu cả hai cùng đúng]* Cả hai cách đều đúng. Có 20 trên 108 câu như vậy.
>
> *[Nếu cả hai cùng sai]* Cả hai cách đều sai. Đây là trường hợp phổ biến nhất, 60 trên 108 câu.
>
> *[Nếu Search-o1 sai, suy luận trực tiếp đúng]* Tìm kiếm lại làm câu trả lời sai đi. Trường hợp này hiếm, chỉ 3 trên 108 câu.
>
> Câu vừa bốc chỉ là một mẫu. Trên cả 108 câu, Search-o1 đúng 45 câu, suy luận trực tiếp đúng 23 câu.

---

## Cảnh 4 · HedgeGate và cách huấn luyện (khoảng 4 phút)
**Thao tác:** mở bước 3 "HedgeGate và huấn luyện". Dừng ở "Cách hoạt động".

> HedgeGate cho mô hình sinh từng khối 768 token. Sau mỗi khối, chuỗi được tách thành các đoạn ở dòng trống.
>
> Tại mỗi ranh giới đoạn, HedgeGate đếm từ do dự trên hai đoạn gần nhất, rồi quy ra mật độ trên một nghìn từ. Mẫu số tối thiểu là 50 từ, để đoạn quá ngắn không bị thổi phồng.
>
> Nếu mật độ vượt τ, hệ thống cắt chuỗi sau đoạn đó, chèn câu gợi ý cùng thẻ mở truy vấn. Mô hình tự viết truy vấn, tối đa 64 token, rồi vòng Search-o1 chạy tiếp.

**Thao tác:** cuộn qua bảng "Tham số".

> Bộ từ có 25 mẫu do dự như "perhaps", "maybe", 11 mẫu kiểm tra, 7 mẫu phản tư.
>
> Tham số chính là τ bằng 36.36, cửa sổ hai đoạn, thời gian chờ 600 token, tối đa ba lần kích hoạt mỗi câu.
>
> HedgeGate không kích hoạt khi mô hình đã viết đáp án. Truy vấn có độ tương tự cosine từ 0.8 trở lên với truy vấn cũ sẽ bị chặn.

**Thao tác:** cuộn tới khung "Điều chúng em gặp khi chạy".

> Ở lượt chạy thử với ngưỡng tạm τ bằng 8, HedgeGate kích hoạt 32 đến 34 lần trên 12 câu, chạy lâu gấp 2.7 đến 4.4 lần Search-o1. Vì vậy τ phải được hiệu chỉnh cẩn thận.

**Thao tác:** cuộn tới "Việc 1". Bấm **Hiệu chỉnh lại τ**. Nói ba dòng sau trong lúc chờ khoảng 35 giây.

> Phần huấn luyện gồm hai việc, đều làm trên tập dev, không cần GPU.
>
> Việc thứ nhất là hiệu chỉnh τ. Chương trình mô phỏng bộ kích hoạt trên vết Search-o1 của 49 câu GPQA dev, với đủ điều kiện như khi chạy thật. τ được thử ở các phân vị từ 70 đến 99.
>
> Chúng em chọn mức cho khoảng một lần kích hoạt mỗi câu, tức theo số lần kích hoạt chứ không theo độ chính xác. Tập kiểm tra không tham gia bước này. Đối chứng ngẫu nhiên được hiệu chỉnh cùng cách.
>
> *[Khi có kết quả]* Kết quả là τ bằng 36.4, ứng với phân vị 95. Đối chứng ngẫu nhiên nhận xác suất 0.0232. Trên hỏi đáp, kể cả ở phân vị 70, bộ kích hoạt chỉ bật 0.14 lần mỗi câu, nên E4 chỉ chạy trên GPQA.

**Thao tác:** cuộn tới "Việc 2" và bảng "20 đặc trưng". Bấm **Huấn luyện lại**.

> Việc thứ hai là huấn luyện bộ cổng hồi quy logistic trên 20 đặc trưng, chia ba nhóm: từ vựng, phân phối token như entropy, ngữ cảnh như độ dài đoạn.
>
> Nhãn được lấy tự động: một đoạn có nhãn 1 nếu ngay sau nó mô hình tự mở thẻ truy vấn.
>
> Mô hình dùng chính quy hóa L2, trọng số lớp cân bằng, kiểm định chéo năm phần chia theo câu hỏi. Tham số C được chọn trong 0.01, 0.1, 1, 10 theo AUROC ngoài phần.
>
> *[Khi có kết quả]* Trên GPQA, AUROC chỉ đạt 0.68, thấp hơn mật độ từ do dự. Trên hỏi đáp đạt 0.91, nhưng hai hệ số lớn nhất là số token kể từ lần tìm trước cùng độ dài đoạn. Đó là tín hiệu cấu trúc, không phải sự do dự.
>
> GPQA lại chỉ có 8 nhãn dương nên dễ quá khớp. Vì vậy E4 dùng thẳng mật độ từ do dự.

**Thao tác:** cuộn tới "Thử tín hiệu", giữ đoạn mẫu 2.

> Khung cuối minh họa tín hiệu: từ do dự được tô màu cam. Đoạn thứ hai có mật độ 140, vượt ngưỡng, nên HedgeGate kích hoạt tại đây.

---

## Cảnh 5 · E2, độ hợp lệ của tín hiệu (khoảng 1 phút 20 giây)
**Thao tác:** mở bước 4 "E2". Dừng ở "Cách làm", rồi khung "Vì sao chúng em làm như vậy".

> Trước khi tốn GPU cho E4, chúng em kiểm tra tín hiệu trên vết E1 đã có. E2 hỏi hai câu. H1: do dự có báo trước câu trả lời sai không? H3: do dự có báo trước lúc mô hình tự tìm không?
>
> Quy tắc đặt trước là nếu AUROC tốt nhất không quá 0.55 cho cả hai nhãn, chúng em bỏ HedgeGate, chuyển sang Search-o1-Lite. Độ dài vết là mốc so sánh.

**Thao tác:** bấm **Tái hiện E2**.

> Hai mươi hai số đều trùng báo cáo.
>
> Với H1 trên GPQA, AUROC là 0.74, nhưng riêng độ dài vết đã đạt 0.69, nên phần thêm không lớn.
>
> Với H3 trên GPQA, AUROC đạt 0.80. Khoảng tin cậy còn rộng, từ 0.60 đến 0.91, vì chỉ có 8 đoạn dương. Trên hỏi đáp chỉ đạt 0.54.
>
> Quanh mỗi lần tự tìm, mật độ do dự tăng từ khoảng 10 lên 15.4 ngay trước truy vấn. Sau khi có kết quả, nó giảm còn 2.2.
>
> Tín hiệu trên GPQA vượt ngưỡng chuyển hướng, nên chúng em tiếp tục với HedgeGate.

---

## Cảnh 6 · E3, thí nghiệm can thiệp (khoảng 1 phút 45 giây)
**Thao tác:** mở bước 5 "E3". Dừng ở "Cách làm".

> E2 chỉ cho biết mô hình muốn tìm ở đâu. E3 can thiệp trực tiếp để xem tìm ở đó có ích không.
>
> Trên mỗi vết dev, chúng em chọn ranh giới có mật độ do dự cao nhất, cùng một ranh giới do dự thấp chọn ngẫu nhiên có seed.
>
> Ranh giới phải nằm trong 70 phần trăm đầu của đầu ra, trước khi mô hình đóng phần suy nghĩ, không đứng ngay trước truy vấn tự phát.
>
> Từ mỗi ranh giới sinh hai nhánh: chạy tiếp bình thường, hoặc bị ép tìm. Δ là lợi ích của ép tìm ở chỗ do dự cao, trừ đi lợi ích ở chỗ do dự thấp.

**Thao tác:** cuộn qua khung "Vì sao chúng em làm như vậy".

> Cùng một thao tác được áp ở cả hai nơi, nên số lần tìm được kiểm soát.
>
> Mười sáu câu được chọn theo giá trị băm của mã câu, vì tệp vết ghi theo thứ tự chạy xong, nên thiên về câu chạy nhanh.

**Thao tác:** bấm **Tái hiện E3**.

> Tám số đều trùng báo cáo. Ở chỗ do dự cao, ép tìm nâng độ đúng từ 50.0 lên 62.5. Ở chỗ do dự thấp, từ 50.0 lên 56.2.
>
> Δ là cộng 6.2 điểm, cùng chiều giả thuyết. Nhưng khoảng tin cậy từ âm 12.5 đến cộng 25, p bằng 1.
>
> Do hạn nộp cùng hạn mức GPU, E3 chỉ có 16 câu, mỗi nhánh một mẫu. Vì vậy đây là thí nghiệm thăm dò.

---

## Cảnh 7 · E4, thử nghiệm trực tuyến (khoảng 2 phút 40 giây)
**Thao tác:** mở bước 6 "E4". Dừng ở "Cách làm", rồi khung "Vì sao chúng em làm như vậy".

> E4 chạy HedgeGate thật trên 50 câu GPQA, so với Search-o1 cùng một bộ kích hoạt ngẫu nhiên với xác suất 0.0232.
>
> Bộ ngẫu nhiên có cùng số lần kích hoạt kỳ vọng. Nếu HedgeGate hơn, phần hơn đến từ thời điểm tìm, không phải từ việc tìm nhiều hơn.
>
> Tiêu chí đặt trước là cận dưới khoảng tin cậy của hiệu so với Search-o1 phải lớn hơn âm 5. Với 50 câu, nửa độ rộng khoảng tin cậy khoảng 12.4 điểm, nên phép thử này có lực kiểm định thấp.

**Thao tác:** bấm **Tái hiện E4**.

> Hai mươi hai số đều trùng báo cáo. HedgeGate đạt 72 phần trăm, Search-o1 68, bộ ngẫu nhiên 64. Suy luận trực tiếp vẫn cao nhất, với 76.
>
> HedgeGate hơn Search-o1 4 điểm: 8 câu chỉ HedgeGate đúng, 6 câu chỉ Search-o1 đúng. Khoảng tin cậy từ âm 10 đến cộng 18, p sau Holm là 0.79, nên tiêu chí chưa đạt.
>
> So với bộ ngẫu nhiên, HedgeGate hơn 8 điểm, p sau Holm là 0.44.

**Thao tác:** cuộn tới khung "Điều chúng em gặp khi chạy". Dừng khoảng 2 giây.

> Khi chạy thật, HedgeGate chỉ kích hoạt 0.74 lần mỗi câu, ít hơn mô phỏng. Một giải thích khả dĩ là vết thật có thêm gợi ý cùng kết quả tìm kiếm.
>
> HedgeGate cũng tốn hơn: token đầu vào của Reason-in-Documents tăng khoảng 3.3 lần, số lời gọi mô hình từ 1.4 lên 8.2 mỗi câu, thời gian trung vị tăng khoảng 2.1 lần.
>
> Do hạn nộp cùng hạn mức GPU, ba đối chứng mô tả, phần hỏi đáp, nhánh AIME24 và AMC23 chưa được chạy.

**Thao tác:** cuộn xuống biểu đồ. Bấm **Bốc ngẫu nhiên**.

> Em bốc ngẫu nhiên một câu GPQA. Biểu đồ chỉ hiện số liệu, không in câu hỏi, theo đề nghị của tác giả GPQA.
>
> Mỗi cột là mật độ từ do dự của một đoạn. Đường gạch là τ, vạch đỏ là lúc HedgeGate kích hoạt.
>
> *[Nếu có vạch đỏ]* Ở câu này, HedgeGate kích hoạt … lần, đúng chỗ cột màu cam vượt đường τ.
>
> *[Nếu không có vạch đỏ]* Ở câu này, HedgeGate không kích hoạt. Có 28 trên 50 câu như vậy.

**Thao tác:** đọc dòng kết quả dưới biểu đồ, rồi đọc nhánh khớp với màn hình.

> *[Nếu có vạch đỏ, HedgeGate đúng, Search-o1 sai]* Ở câu này, HedgeGate đúng còn Search-o1 sai. Có 5 trên 50 câu như vậy.
>
> *[Nếu có vạch đỏ, HedgeGate sai, Search-o1 đúng]* Ở câu này, HedgeGate sai còn Search-o1 đúng. Tìm thêm không phải lúc nào cũng có ích.
>
> *[Nếu không có vạch đỏ nhưng hai nhánh khác kết quả]* Khác biệt này đến từ lấy mẫu ngẫu nhiên khi sinh, không phải từ HedgeGate.
>
> *[Nếu hai nhánh cùng kết quả]* Hai nhánh cho cùng kết quả ở câu này.
>
> Một câu chỉ là một mẫu. Kết luận chung phải dựa trên cả bảng ở trên.

---

## Cảnh 8 · Chạy thử bộ điều phối (khoảng 1 phút)
**Thao tác:** mở bước 7 "Chạy thử". Bấm **Câu kiểm tra ngẫu nhiên**. Chọn **HedgeGate**, giữ **Mô hình giả lập**, bấm **Chạy**. Chờ khoảng 15 giây.

> Bước cuối chạy toàn bộ vòng lặp trên máy này, với một câu kiểm tra bốc ngẫu nhiên. Dòng xanh cho biết câu trả lời thật của mô hình trên Kaggle.
>
> Máy này không có GPU, nên em dùng mô hình giả lập viết theo kịch bản cố định. Đáp án của nó không có ý nghĩa. Demo cũng hạ ngưỡng τ để thấy rõ cơ chế kích hoạt.
>
> Mọi bước còn lại đều chạy thật: tìm trên Wikipedia, tinh lọc, chèn câu gợi ý của HedgeGate, chấm điểm. Với máy chủ vLLM trên Kaggle, cùng vòng lặp này chạy được với mô hình thật.

### Cảnh phụ (tùy chọn) · Mô hình thật trên Kaggle

Chỉ quay cảnh này nếu đã chạy sẵn sổ tay `demo/kaggle_live/SearchO1_HedgeGate_live.ipynb`. Máy chủ vLLM cần 10–15 phút để khởi động. Cảnh này thêm khoảng 1–2 phút.

**Thao tác:** chạy ô số 6, rồi các ô của "Demo 1".

> Đây là sổ tay Kaggle chạy Qwen3-14B thật trên hai GPU T4. Em chạy ô bốc ngẫu nhiên, máy chọn một câu trong đúng 108 câu kiểm tra ở trên.
>
> *(đọc câu hỏi, chờ mô hình chạy xong, rồi đọc đáp án của mô hình cùng đáp án đúng)*

---

## Cảnh 9 · Kết thúc (khoảng 1 phút)
**Thao tác:** quay lại bước 0 "Tổng quan".

> Em xin tổng kết. E1 tái hiện được chiều của bài báo trên bốn bộ hỏi đáp, nhưng ngược chiều trên GPQA.
>
> HedgeGate cho ước lượng cùng chiều giả thuyết trên GPQA, nhưng cỡ mẫu chưa đủ để xác nhận. HedgeGate cũng tốn chi phí hơn Search-o1.
>
> Chúng em rút ra ba điều. Thứ nhất, tách tập dev khỏi tập kiểm tra, viết giả thuyết trước khi chạy, để đọc kết quả trung thực. Thứ hai, một token đặt sai chỗ cũng làm sai cả loạt thí nghiệm, nên rà soát mã rất quan trọng. Thứ ba, với mẫu nhỏ, phải báo cáo khoảng tin cậy, không chỉ điểm trung bình.
>
> Mọi con số trong demo đều tính lại được từ bản ghi thật. Các ví dụ đều do máy bốc ngẫu nhiên. Em xin cảm ơn thầy đã lắng nghe.

---

## Nếu có sự cố khi quay

| Sự cố | Cách xử lý |
|---|---|
| Nút "Tái hiện" báo thiếu thư viện | Chạy `chay_demo.bat` (tự dùng môi trường `dmml-searcho1` nếu có), hoặc cài theo `Code/search_01_develop/requirements.txt` |
| Báo "Đang có một tiến trình khác chạy" | Đợi nút đang chạy xong; demo chỉ chạy một việc mỗi lúc |
| Câu vừa bốc có vết rất dài | Bấm **Hiện hết** rồi cuộn nhanh tới dòng kết luận |
| Muốn mở lại đúng câu đã bốc | Chọn trong ô "hoặc tự chọn một câu" theo bộ, số câu, mã ghi trên dòng xanh |
| Mất mạng ở cảnh 8 | Bỏ cảnh 8. Các cảnh 1–7 không cần mạng |
| Muốn mở sẵn kết quả | Thêm `?auto=1` vào địa chỉ, ví dụ `http://127.0.0.1:8765/?auto=1#e4`. Trang tự bấm nút tái hiện đầu tiên của bước đó |
