# -*- coding: utf-8 -*-
"""Lời thoại thuyết trình cho SearchO1_HedgeGate_15phut.pptx (bản dài, ~20–25 phút).

Mỗi phần tử: (tiêu đề slide, lời thoại). Thời lượng mỗi slide được tính từ số từ
(tốc độ nói WPM từ/phút, làm tròn 5 giây). build_deck_v2.py ghi lời thoại vào speaker notes.
"""

WPM = 150

_RAW = [
    ('Bìa',
     'Kính chào thầy và các bạn. Nhóm em gồm Nguyễn Sơn Tùng, Võ Thị Thúy Ngân và Nguyễn Trang Nhung. Hôm nay nhóm '
     'xin trình bày đề tài Search-o1 – mô hình suy luận lớn tăng cường tìm kiếm tác tử, một công trình được công bố tại '
     'hội nghị EMNLP 2025 – cùng với hướng phát triển mà nhóm đề xuất, gọi là HedgeGate. Bài trình bày gồm ba phần. '
     'Phần một nói về bài toán và phương pháp Search-o1. Phần hai trình bày kết quả thực nghiệm, gồm cả kết quả của bài '
     'báo gốc và kết quả tái hiện của nhóm. Phần ba là đề xuất HedgeGate và các thí nghiệm kiểm chứng.'),

    ('Chuyển mục 01', 'Trước hết là phần một: bài toán và Search-o1.'),

    ('Mô hình suy luận giỏi, nhưng tri thức thì tĩnh',
     'Những năm gần đây xuất hiện một thế hệ mô hình mới gọi là mô hình suy luận lớn, như OpenAI-o1, Qwen-QwQ hay '
     'DeepSeek-R1. Các mô hình này giải bài khó bằng cách viết ra một chuỗi suy luận rất dài trước khi trả lời, và đạt '
     'kết quả rất tốt trên toán, lập trình và khoa học. Tuy nhiên, tri thức của chúng nằm tĩnh trong tham số từ lúc huấn '
     'luyện. Khi gặp một chỗ không chắc, mô hình không có cách nào tra cứu, nên nó tự đoán rồi suy luận tiếp. Bài báo '
     'gốc đo được rằng trên tập GPQA diamond, mô hình QwQ-32B dùng từ “perhaps” – tức là “có lẽ” – hơn 30 lần trong mỗi '
     'lần suy luận. Vấn đề là chỉ cần một giả định sai ở bước giữa, sai số sẽ lan sang tất cả các bước sau, và đây cũng '
     'là một dạng ảo giác. Vì vậy câu '
     'hỏi xuyên suốt của đề tài là: khi nào mô hình nên tìm kiếm, và dùng kết quả tìm được như thế nào?'),

    ('Từ LLM đến mô hình suy luận lớn (LRM)',
     'Để hiểu rõ bối cảnh, nhóm nhìn lại ba bậc phát triển. Bậc đầu là mô hình ngôn ngữ lớn thông thường, mọi tri thức '
     'được mã hóa trong tham số. Bậc thứ hai là Chain-of-Thought, tức là cho mô hình viết các bước trung gian trước khi '
     'trả lời, giúp giải các bài nhiều bước tốt hơn. Bậc thứ ba là mô hình suy luận lớn: thay vì chỉ tăng kích thước lúc '
     'huấn luyện, nó dùng thêm tính toán ngay lúc suy luận, được huấn luyện bằng học tăng cường quy mô lớn như thuật toán '
     'GRPO của DeepSeek-R1, để sinh ra chuỗi suy luận rất dài, biết tự kiểm tra và quay lui. Nhưng mô hình suy luận lớn '
     'có ba hạn chế. Thứ nhất là thiếu tri thức, như vừa nói. Thứ hai là suy nghĩ quá mức: tốn rất nhiều token kể cả với '
     'câu hỏi đơn giản. Thứ ba, theo nhóm tác giả, việc tối ưu mạnh cho suy luận làm giảm khả năng đọc hiểu tài liệu dài. '
     'Hạn chế thứ nhất và thứ ba chính là động lực của Search-o1.'),

    ('Từ RAG tiêu chuẩn đến RAG tác tử',
     'Bên trái là RAG tiêu chuẩn với luồng xử lý cố định: nhận câu hỏi, truy xuất một lần, ghép các tài liệu vào ngữ '
     'cảnh, rồi sinh câu trả lời. Cách này phù hợp với câu hỏi một bước, khi ta biết ngay từ đầu cần tìm gì. Bên phải là '
     'RAG tác tử, trong đó tìm kiếm trở thành một hành động mà chính mô hình quyết định: khi nào cần tìm, tìm nội dung gì, '
     'và khi nào thì dừng. Việc tìm có thể lặp lại nhiều lần trong một phiên suy luận, mỗi lần nhắm vào đúng chỗ thiếu '
     'tri thức ở bước hiện tại. Tuy vậy vẫn còn một vấn đề: tài liệu Web dài và nhiễu, chèn nguyên văn '
     'vào chuỗi suy luận thì dễ làm rối mạch. Search-o1 giải quyết điểm này bằng mô-đun Reason-in-Documents.'),

    ('Đề tài làm gì?',
     'Đề tài của nhóm đi theo hai bước. Bước một là tái hiện Search-o1 ở quy mô thu nhỏ với một mô hình nền mới là '
     'Qwen3-14B, kèm theo công cụ tìm kiếm mới. Điểm khác so với bài báo là nhóm không chỉ so điểm trung bình mà dùng '
     'khoảng tin cậy bootstrap và kiểm định McNemar có hiệu chỉnh Holm, để biết chênh lệch nào thật sự đáng tin. Bước '
     'hai là đề xuất một cải tiến tên là HedgeGate: kích hoạt tìm kiếm dựa trên các từ do dự trong chuỗi suy luận, và '
     'kiểm chứng bằng ba thí nghiệm có giả thuyết được viết ra trước khi có kết quả. Nền tảng cho cả hai bước là ba '
     'việc: hệ thống hóa lý thuyết liên quan, đối chiếu mô tả trong bài báo với mã nguồn công bố để tìm các chi tiết '
     'cài đặt có thể ảnh hưởng tới số liệu, và phân tích lại các kết quả đã công bố.'),

    ('Ba cách suy luận trên cùng một bài hóa GPQA',
     'Để thấy rõ ý tưởng, đây là ví dụ được dùng trong bài báo gốc. Câu hỏi GPQA cho trans-cinnamaldehyde đi qua ba '
     'phản ứng liên tiếp và hỏi sản phẩm cuối có bao nhiêu nguyên tử carbon; đáp án đúng là 11. Ở cột thứ nhất, suy '
     'luận trực tiếp không có tìm kiếm, nên mô hình tự đoán: “perhaps cấu trúc là C6H5CH=CH-CO-CH3”, một cấu trúc sai, và '
     'cuối cùng ra 10. Ở cột thứ hai, RAG tác tử có tìm đúng thứ cần tìm, tức là cấu trúc của trans-cinnamaldehyde, '
     'nhưng tài liệu trả về dài và dư thừa được chèn thẳng vào chuỗi, làm gián đoạn mạch suy luận, và đáp án là 14. Ở '
     'cột thứ ba, Search-o1 cũng tìm như vậy, nhưng tài liệu được tinh lọc thành đúng một câu: cấu trúc là C6H5CH=CHCHO. '
     'Nhờ thông tin ngắn và chính xác, mô hình suy luận mạch lạc và ra đúng 11.'),

    ('Search-o1 = RAG tác tử + Reason-in-Documents',
     'Cơ chế của Search-o1 gồm năm bước. Đầu tiên, mô hình suy luận bình thường. Khi nhận ra mình thiếu tri thức, nó tự '
     'viết một truy vấn đặt giữa hai thẻ đặc biệt là begin search query và end search query, ngay trong chuỗi suy luận. '
     'Khi gặp thẻ đóng, hệ thống dừng sinh, trích truy vấn ra và tìm trên Web để lấy các trang đầu. Các trang này được '
     'đưa vào Reason-in-Documents để tinh lọc. Sau đó kết quả tinh lọc được chèn trở lại chuỗi giữa hai thẻ kết quả, và '
     'mô hình tiếp tục suy luận. Vòng này có thể lặp nhiều lần, với giới hạn số lần tìm, ví dụ trong mã nguồn là 5 lần, '
     'và 10 lần với các bộ hỏi đáp nhiều bước. Có hai điểm quan trọng: tài liệu dài được rút thành vài câu súc tích, và '
     'toàn bộ quá trình được điều khiển bằng chỉ dẫn, không cần huấn luyện thêm, nên có thể áp dụng cho nhiều mô hình '
     'khác nhau.'),

    ('Reason-in-Documents: tinh lọc hai giai đoạn',
     'Đi sâu hơn vào Reason-in-Documents. Mô-đun này dùng chính mô hình suy luận nhưng với một chỉ dẫn riêng, chạy tách '
     'khỏi chuỗi suy luận chính. Đầu vào là các trang Web; trong mã nguồn, mỗi trang không được đưa vào toàn bộ mà chỉ '
     'lấy một cửa sổ khoảng ba nghìn ký tự quanh câu khớp nhất với đoạn trích. Ở giai đoạn một, mô hình phân tích tài '
     'liệu dựa trên chuỗi suy luận trước đó và truy vấn hiện tại. Ở giai đoạn hai, nó viết phần “Final Information” ngắn '
     'gọn để chèn lại; nếu không có gì hữu ích thì trả về câu “No helpful information found”. Ưu điểm là không cần huấn '
     'luyện, việc đọc tài liệu được điều kiện hóa trên cả ngữ cảnh suy luận chứ không chỉ truy vấn, và chuỗi chính giữ '
     'được ngắn gọn. Đổi lại, mỗi lần tìm tốn thêm một lượt sinh của mô hình lớn, và chính mô-đun này cũng có thể suy '
     'diễn sai – trong ví dụ GPQA, đoạn tinh lọc đầu tiên đã có một suy diễn sai về số carbon.'),

    ('Chuyển mục 02', 'Tiếp theo là phần hai: kết quả thực nghiệm.'),

    ('Kết quả gốc: lợi ích lớn nhất ở hỏi đáp nhiều bước',
     'Bài báo gốc đánh giá trên năm bộ suy luận khó và sáu bộ hỏi đáp miền mở. Biểu đồ này là mức tăng của Search-o1 so '
     'với suy luận trực tiếp, cùng dùng QwQ-32B, theo số liệu công bố. Lợi ích lớn nhất nằm ở bốn bộ hỏi đáp nhiều bước, '
     'tăng từ 7.6 đến 23.6 điểm EM. GPQA – bộ câu hỏi khoa học trình độ tiến sĩ được thiết kế để khó tra Google – tăng '
     '5.5 điểm. Còn với toán chỉ tăng 2.5 đến 3.4 điểm, và LiveCodeBench không tăng. Một lưu ý quan trọng: bài báo chỉ chạy một lần, '
     'không báo khoảng tin cậy.'),

    ('Đóng góp riêng của từng thành phần',
     'Từ bảng của bài báo, nhóm tính chênh lệch giữa các cấu hình cùng dùng QwQ-32B, thể hiện bằng bản đồ nhiệt này; '
     'màu đỏ là giảm, màu xám đậm là tăng. Có ba điểm mà bài báo chưa phân tích kỹ. Một, RAG tiêu chuẩn có thể gây hại: '
     'giảm 3.3 điểm trên AIME24 và 8.9 điểm trên LiveCodeBench, có lẽ vì tài liệu tìm theo đề bài thi đấu chỉ gây nhiễu. '
     'Hai, hàng Search-o1 so với RAgent gần như là thí nghiệm bỏ Reason-in-Documents: lợi ích chỉ rõ trên lập trình, '
     'cộng 6.2 điểm, tức là mô-đun tinh lọc chủ yếu loại bỏ tác hại của tài liệu nhiễu. Ba, mức hơn 2 điểm trên GPQA '
     'chỉ tương ứng khoảng 4 trên 198 câu; kể cả khi cả 4 câu đều nghiêng về một phía, giá trị p của kiểm định McNemar '
     'vẫn là 0.125, nên chưa đủ để kết luận.'),

    ('Tái hiện: thu nhỏ để vừa tài nguyên tính toán',
     'Sang phần tái hiện. Do giới hạn tài nguyên, nhóm thay QwQ-32B bằng Qwen3-14B bản lượng tử hóa AWQ, chạy trên hai '
     'GPU T4; mô hình này được chọn sau khi chạy thử ba cỡ 4B, 8B và 14B. Công cụ tìm kiếm Bing được thay bằng Google '
     'qua dịch vụ Serper cho GPQA và Wikipedia cho các bộ hỏi đáp. Tập kiểm tra được thu nhỏ còn 50 câu GPQA và 27 câu '
     'mỗi bộ hỏi đáp. Bù lại cho cỡ mẫu nhỏ, nhóm đánh giá bằng khoảng tin cậy '
     'bootstrap và kiểm định McNemar có hiệu chỉnh Holm. Vì mô hình, công cụ và dữ liệu đều đã khác, nhóm chỉ so chiều '
     'chênh lệch, không so giá trị tuyệt đối.'),

    ('Tái hiện với Qwen3-14B: hỏi đáp nhiều bước đúng chiều',
     'Kết quả trên bốn bộ hỏi đáp nhiều bước: Search-o1 hơn suy luận trực tiếp ở cả bốn bộ, đúng chiều với bài báo, mức '
     'tăng từ 7.4 đến 29.6 điểm EM. HotpotQA và 2WikiMultihopQA cùng tăng 22.2 điểm, khá gần với bài báo. MuSiQue tăng '
     'từ 3.7 lên 33.3, một phần vì khi không tìm kiếm Qwen3 chỉ trả lời đúng một câu. Bamboogle chỉ tăng 7.4 điểm, tức '
     'khoảng hai câu. Khoảng tin cậy bootstrap ở ba bộ đầu không chứa 0, nhưng sau khi hiệu chỉnh Holm cho bảy phép so '
     'sánh thì chưa chênh lệch nào đạt mức ý nghĩa 0.05; gần nhất là MuSiQue với p bằng 0.055. Vì vậy kết quả này cùng '
     'chiều với bài báo và mang tính gợi ý, nhưng cần mẫu lớn hơn để xác nhận.'),

    ('Cái giá của tìm kiếm — điều bài báo chưa đo',
     'Bài báo gốc không báo cáo chi phí, nên nhóm đo thêm. Trên các bộ hỏi đáp, chuỗi suy luận chính của Search-o1 thực '
     'ra ngắn hơn, nhưng khi tính cả token của Reason-in-Documents thì tổng token mỗi câu gấp 1.3 đến 2.1 lần. Thời gian '
     'trung vị mỗi câu gấp 18 đến 47 lần suy luận trực tiếp, vì mỗi lần tìm kéo theo một lần gọi API tìm kiếm, một lần '
     'tải trang và một lượt sinh tinh lọc. Một quan sát thú vị khác: trong 318 thẻ truy vấn mà Search-o1 sinh ra, chỉ 66 '
     'thẻ nằm trong phần suy nghĩ. Nghĩa là Qwen3 thường nghĩ xong rồi mới tìm, khác với giả định của Search-o1 rằng '
     'mô hình sẽ tìm ngay giữa chuỗi suy luận khi gặp chỗ thiếu tri thức.'),

    ('Trên GPQA, mô hình hiếm khi tự tìm kiếm',
     'Trên GPQA thì kết quả khác hẳn. Suy luận trực tiếp đạt 76%, RAG tiêu chuẩn 74%, còn Search-o1 chỉ 68%. Khoảng tin '
     'cậy của chênh lệch giữa Search-o1 và suy luận trực tiếp là từ trừ 22 đến cộng 6 điểm, chứa 0, nên chưa thể nói '
     'Search-o1 kém hơn. Nguyên nhân khả dĩ nằm ở hình bên phải: Qwen3 chỉ tự sinh truy vấn ở 5 trên 50 câu GPQA, trong '
     'khi ở hỏi đáp là 70 đến 100% số câu. Ngoài ra, suy '
     'luận trực tiếp của Qwen3 đã đạt 76%, cao hơn nhiều so với 58.1% của QwQ trong bài báo, nên còn ít chỗ để cải thiện. '
     'Tóm lại, mô hình biết tìm khi tra cứu sự kiện, nhưng gần như bỏ qua công cụ với câu hỏi chuyên môn. Đây chính là '
     'khoảng trống mà HedgeGate nhắm tới.'),

    ('Từ do dự: Qwen3 khác QwQ',
     'Nhóm cũng lặp lại phép đếm từ do dự của bài báo với Qwen3. Kết quả cho thấy Qwen3 dùng bộ từ rất khác QwQ: từ '
     '“perhaps” xuất hiện ít hơn ba đến sáu lần, trong khi “wait” lại nhiều hơn khoảng ba lần. Với Qwen3, Search-o1 có '
     'làm giảm số lần “wait” và “alternatively” so với suy luận trực tiếp, nhưng khi tính trên mỗi nghìn từ thì mức giảm '
     'biến mất – ví dụ mật độ “wait” là 6.52 và 6.50. Tức là số đếm giảm chủ yếu vì đầu ra ngắn hơn, chứ không phải mô '
     'hình bớt do dự. Bài học rút ra cho HedgeGate: danh sách từ do dự cần được chọn và kiểm tra riêng cho từng mô hình '
     'nền.'),

    ('Chuyển mục 03', 'Phần ba: đề xuất HedgeGate.'),

    ('HedgeGate: chủ động tìm kiếm khi mô hình do dự',
     'Ý tưởng của HedgeGate xuất phát từ một quan sát rất đời thường: khi một người giải bài viết “có lẽ”, “tôi không '
     'chắc”, đó thường là lúc nên đi tra cứu. HedgeGate đọc chuỗi suy luận trong lúc mô hình đang viết. Thay vì để mô '
     'hình sinh liền một mạch, bộ điều phối cho sinh từng khối tối đa 768 token. Sau mỗi khối, nó đo mật độ từ do dự trên '
     'hai đoạn gần nhất, tức là số từ như “perhaps”, “maybe”, “I think” trên mỗi nghìn từ. Nếu mật độ vượt ngưỡng 36.4, '
     'nó chèn một câu gợi ý cùng thẻ mở truy vấn để chính mô hình viết truy vấn, rồi phần tìm kiếm và tinh lọc diễn ra '
     'như Search-o1. Về thiết kế, HedgeGate không huấn luyện gì và coi mô hình là hộp đen, không đọc trọng số hay trạng '
     'thái ẩn; ngưỡng được cố định trên tập dev; và có thêm bộ lọc chặn các truy vấn gần trùng với truy vấn đã tìm.'),

    ('Khi nào HedgeGate kích hoạt?',
     'Cụ thể, HedgeGate chỉ kích hoạt khi thỏa đồng thời năm điều kiện: mật độ do dự vượt ngưỡng 36.4, ứng với phân vị '
     '95 trên tập dev; số lần tìm còn dưới giới hạn của Search-o1; số lần kích hoạt dưới 3; đã qua ít nhất 600 token kể '
     'từ lần tìm trước để tránh tìm dồn dập; và mô hình chưa bắt đầu viết đáp án. Câu gợi ý được chèn là: “Hmm, I am not '
     'fully certain about this. Let me verify it with a quick search.” Để tách lợi ích của '
     'thời điểm tìm khỏi lợi ích của việc tìm nhiều hơn, nhóm so với một bộ kích hoạt ngẫu nhiên có cùng số lần kích hoạt '
     'kỳ vọng, khoảng một lần mỗi câu.'),

    ('HedgeGate khác gì các công trình gần nhất?',
     'Bảng này so HedgeGate với các công trình gần nhất. SELFDOUBT dùng tỉ số từ do dự trên từ kiểm tra, nhưng chỉ để đo '
     'độ bất định trên vết đã hoàn tất, đạt AUROC trung bình 0.751. TrigReason dùng từ do dự để chuyển việc sang một mô '
     'hình lớn hơn, không tìm web. ReaLM-Retrieve học chính sách truy xuất bằng học tăng cường, nên cần huấn luyện. '
     'Probe&Prefill thêm bộ quyết định cho Search-o1 nhưng phải đọc trạng thái ẩn của mô hình. Mỗi thành phần của '
     'HedgeGate đều có tiền lệ; điểm mới nằm ở cách kết hợp: dùng từ do dự của mô hình suy luận để kích hoạt tìm kiếm '
     'web, không huấn luyện, chạy trong vòng lặp Search-o1, và có đối chứng ngẫu nhiên.'),

    ('Ba thí nghiệm kiểm chứng HedgeGate',
     'Nhóm kiểm chứng bằng ba thí nghiệm, đánh số tiếp theo thí nghiệm tái hiện E1. E2 hỏi: tín hiệu do dự có báo trước '
     'câu trả lời sai, và có báo trước lần mô hình tự tìm hay không; thí nghiệm này dùng lại vết suy luận của E1 trên '
     'tập dev nên không tốn thêm GPU. E3 là thí nghiệm can thiệp: từ cùng một đoạn suy luận, nhóm rẽ hai nhánh, một nhánh '
     'sinh tiếp bình thường và một nhánh ép tìm kiếm, thực hiện ở chỗ do dự cao và chỗ do dự thấp, trên 16 câu GPQA. E4 '
     'là chạy thật trên 50 câu GPQA kiểm tra. Mọi giả thuyết được viết ra trước khi có kết quả, và mọi ngưỡng được cố '
     'định trên 129 câu dev trước khi chạy tập kiểm tra.'),

    ('Tín hiệu do dự có thật sự mang thông tin?',
     'Kết quả E2. Với nhãn câu trả lời sai, mật độ do dự đạt AUROC 0.74 trên GPQA, gần con số 0.751 của SELFDOUBT. '
     'Nhưng riêng độ dài chuỗi suy luận đã đạt 0.69, nên phần thông tin thêm của từ do dự chỉ khoảng 0.05 – còn nhỏ. Với '
     'nhãn lần mô hình tự tìm, AUROC đạt 0.80 trên GPQA, dù chỉ dựa trên 8 đoạn dương trong khoảng 2 800 đoạn; còn trên '
     'hỏi đáp chỉ 0.54, vì ở đó mô hình tự tìm ở những vị trí đoán được theo cấu trúc chứ không phải sau khi do dự. Phân '
     'tích quanh mỗi lần tự tìm trên GPQA cho thấy mật độ do dự tăng từ khoảng 10 lên 15.4 ngay trước truy vấn, rồi giảm '
     'còn 2.2 sau khi có kết quả. Về E3, ép tìm ở chỗ do dự cao có lợi hơn chỗ do dự thấp 6.2 điểm, cùng chiều giả '
     'thuyết, nhưng với 16 câu thì khoảng tin cậy chứa 0, chưa xác nhận được.'),

    ('E4: HedgeGate gần mức suy luận trực tiếp nhất',
     'Đây là kết quả chính, E4 trên 50 câu GPQA. HedgeGate đạt 72%, hơn Search-o1 4 điểm, gồm 8 câu chỉ HedgeGate đúng '
     'và 6 câu chỉ Search-o1 đúng; và hơn bộ kích hoạt ngẫu nhiên 8 điểm. Trong các phương pháp có tìm kiếm, HedgeGate '
     'gần suy luận trực tiếp nhất, vốn vẫn cao nhất với 76%. Tuy nhiên p sau hiệu chỉnh Holm là 0.79 và 0.44, nên các '
     'chênh lệch này cần xác nhận trên mẫu lớn hơn. Về chi phí, chuỗi chính gần như không đổi, nhưng token đầu vào của Reason-in-Documents tăng khoảng 3.3 '
     'lần, số lời gọi mô hình từ 1.4 lên 8.2 mỗi câu, và thời gian mỗi câu tăng khoảng 2.1 lần.'),

    ('Đối chiếu với giả thuyết đăng ký trước',
     'Đối chiếu với bảy giả thuyết đã viết trước. H1, từ do dự báo trước câu sai, được ủng hộ yếu vì phần thêm so với độ '
     'dài nhỏ. H2, Search-o1 bớt từ do dự, không được ủng hộ sau khi chuẩn hóa theo độ dài. H3, từ do dự báo trước lần tự '
     'tìm, được ủng hộ trên GPQA nhưng không trên hỏi đáp. H4 và H5 có ước lượng cùng chiều với dự đoán nhưng chưa xác '
     'nhận được do cỡ mẫu nhỏ. H6 và H7 chưa kiểm định vì các nhánh tương ứng chưa chạy.'),

    ('Kết luận',
     'Tóm lại, đề tài có ba kết luận chính. Thứ nhất, phân tích lại kết quả công bố cho thấy Search-o1 có lợi nhất ở hỏi '
     'đáp nhiều bước và câu hỏi khoa học chuyên sâu, còn với toán và lập trình chỉ tăng nhẹ; và nhiều chênh lệch nhỏ '
     'trong bài báo chưa được kiểm định. Thứ hai, khi tái hiện với Qwen3-14B, hiệu quả của Search-o1 phụ thuộc vào việc '
     'mô hình nền có chịu tự sinh truy vấn hay không: tốt trên hỏi đáp, nhưng chưa có lợi thế trên GPQA. Thứ ba, từ do '
     'dự là một tín hiệu rẻ, đọc trực tiếp từ văn bản, và hợp lý để quyết định khi nào tìm kiếm, đặc biệt với câu hỏi '
     'chuyên môn mà mô hình ít tự tìm – nhưng cần kiểm chứng trên mẫu lớn hơn.'),

    ('Hạn chế và hướng phát triển',
     'Đề tài còn một số hạn chế. Cỡ mẫu nhỏ, 50 và 27 câu, nên khoảng tin cậy rộng và kết luận mới dừng ở chiều của ước '
     'lượng. Nhãn tự giám sát chỉ là xấp xỉ, với 8 nhãn dương trên GPQA. Bộ từ do dự phụ thuộc mô hình nền. Và trên '
     'GPQA, suy luận trực tiếp vẫn cao nhất, trong khi HedgeGate tốn thêm chi phí. Hướng tiếp theo gồm bốn việc: mở '
     'rộng E4 sang hỏi đáp, thêm các đối chứng và tăng cỡ mẫu; xây dựng Search-o1-Lite, thay Reason-in-Documents bằng '
     'một bộ tinh lọc nhẹ hơn để giảm chi phí; thử học tăng cường thu nhỏ trên mô hình khoảng 1.5 tỉ tham số với GRPO và '
     'LoRA; và mở rộng sang tiếng Việt với các bộ VIMQA và UIT-ViQuAD 2.0.'),

    ('Cảm ơn',
     'Phần trình bày của nhóm em đến đây là kết thúc. Nhóm xin cảm ơn thầy và các bạn đã lắng nghe, và rất mong nhận '
     'được câu hỏi cũng như góp ý.'),
]


def _secs(text):
    n = len(text.split())
    return max(5, int(round(n / WPM * 60 / 5.0)) * 5)


SCRIPT = [(t, _secs(x), x) for t, x in _RAW]
