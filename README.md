# Search-o1: bản dịch, tái hiện và hướng phát triển HedgeGate

Đồ án cuối kỳ môn **Học máy và Khai phá dữ liệu**, Trường Đại học Khoa học Tự nhiên, ĐHQG Hà Nội.
Giảng viên: PGS.TS Trần Trọng Hiếu. Hà Nội, 11/2026.

Nhóm thực hiện: Nguyễn Sơn Tùng, Võ Thị Thúy Ngân, Nguyễn Trang Nhung.

Bài báo nghiên cứu: X. Li và cộng sự, *Search-o1: Agentic Search-Enhanced Large Reasoning Models*, EMNLP 2025, tr. 5420–5438. Bản PDF nằm trong thư mục `docs/`.

Đồ án gồm ba phần:

1. Dịch toàn văn bài báo sang tiếng Việt.
2. Tái hiện Search-o1 ở quy mô thu nhỏ với Qwen3-14B-AWQ trên GPU miễn phí của Kaggle.
3. Đề xuất, cài đặt và kiểm chứng một hướng phát triển: **HedgeGate**. HedgeGate chủ động kích hoạt tìm kiếm khi mật độ từ do dự trong chuỗi suy luận vượt một ngưỡng.

Ngoài ra, nhóm chuẩn bị một chương trình demo để quay video trình bày.

## Sản phẩm

| Sản phẩm | Tệp | Mô tả |
|---|---|---|
| Bản dịch | `docs/Paper translation/BanDich_SearchO1.pdf` | Toàn văn bài báo, gồm tài liệu tham khảo và phụ lục A–F (40 trang) |
| Báo cáo | `report/DoAn.pdf` | 6 chương và 2 phụ lục (79 trang) |
| Mã nguồn LaTeX của báo cáo | `DMML_Project_v3.zip` | Mã nguồn trong thư mục `report/` đã đóng gói (không gồm slide) |
| Slide thuyết trình | `report/Slide/SearchO1_HedgeGate.pptx` | 28 slide; lời thoại của từng slide nằm trong phần ghi chú |
| Lời thoại thuyết trình | `report/Slide/Script_thuyet_trinh.docx` | Lời thoại viết theo thứ tự từng slide |
| Mã nguồn | `Code/search_01_develop/` | Mã tái hiện Search-o1 và HedgeGate, kèm kết quả tải về từ Kaggle |
| Mã nguồn đóng gói | `Code_SearchO1_HedgeGate.zip` | Thư mục `search_01_develop/` kèm lịch sử git |
| Demo | `demo/` | Chương trình web tái hiện từng thí nghiệm (cách làm, tham số, lý do chọn cách làm, tính lại số liệu từ bản ghi Kaggle, ví dụ bốc ngẫu nhiên từ tập kiểm tra) và kịch bản quay video |

## Cấu trúc thư mục

```text
Final report/
├── Yêu cầu của thầy.jpg            yêu cầu của học phần
├── docs/
│   ├── Paper_Search-o1 Agentic Search-Enhanced Large Reasoning Models.pdf   bài báo gốc
│   └── Paper translation/          bản dịch
│       ├── BanDich_SearchO1.tex    tệp chính
│       ├── BanDich_SearchO1.pdf    bản dịch đã biên dịch
│       ├── sections/               các mục của bài báo, từ tóm tắt đến phụ lục F
│       └── Hinhve/                 hình lấy từ bài gốc
├── report/                         báo cáo theo mẫu của HUS
│   ├── DoAn.tex                    tệp chính
│   ├── DoAn.pdf                    báo cáo đã biên dịch
│   ├── Chuong/                     các chương và phụ lục
│   ├── So_lieu/                    bảng số liệu sinh từ kết quả thực nghiệm
│   ├── Hinhve/                     hình vẽ
│   ├── Slide/                      slide, lời thoại và script dựng slide
│   ├── Danh_sach_tai_lieu_tham_khao.bib
│   └── .latexmkrc                  cấu hình latexmk cho MiKTeX
├── Code/
│   ├── search_01_develop/          mã nguồn của nhóm (kho git riêng)
│   ├── Search-o1/                  bản sao kho gốc RUC-NLPIR/Search-o1 tại commit c76a700, không sửa
│   └── Xem_thay_doi_VSCode/        bản làm việc phụ của search_01_develop, dùng để xem thay đổi trong VS Code
├── demo/                           chương trình demo và kịch bản quay video
├── DMML_Project.zip                bản báo cáo ban đầu của nhóm, giữ lại để đối chiếu
├── DMML_Project_v3.zip             mã nguồn LaTeX của báo cáo hiện tại (không gồm slide)
└── Code_SearchO1_HedgeGate.zip     mã nguồn đóng gói để nộp
```

Thư mục `Code/Xem_thay_doi_VSCode/` đặt ở commit chứa nguyên mã gốc của Search-o1. Mọi tệp của nhóm đã được đưa vào vùng chờ commit (staged). Khi mở mục *Source Control* của VS Code, người đọc thấy toàn bộ thay đổi của nhóm so với mã gốc.

## Thiết lập thực nghiệm

- **Mô hình nền:** Qwen3-14B-AWQ. Bài báo gốc dùng QwQ-32B-Preview.
- **Phần cứng:** Kaggle, 2 × NVIDIA T4. Mô hình được phục vụ bằng vLLM.
- **Công cụ tìm kiếm:** Serper (Google) và Wikipedia. Bing Search API mà bài báo dùng đã ngừng hoạt động từ 11/08/2025.
- **Dữ liệu kiểm tra:** 50 câu GPQA diamond. Mỗi bộ HotpotQA, 2WikiMultihopQA, MuSiQue, Bamboogle lấy 27 câu đầu của tập kiểm tra.

## Kết quả chính

### Tái hiện Search-o1 (E1)

| Bộ dữ liệu | Độ đo | Trực tiếp | Search-o1 | Trực tiếp (bài báo) | Search-o1 (bài báo) |
|---|---|---:|---:|---:|---:|
| GPQA diamond | Pass@1 | 76.0 | 68.0 | 58.1 | 63.6 |
| HotpotQA | EM | 22.2 | 44.4 | 25.4 | 45.2 |
| 2WikiMultihopQA | EM | 22.2 | 44.4 | 34.4 | 58.0 |
| MuSiQue | EM | 3.7 | 33.3 | 9.0 | 16.6 |
| Bamboogle | EM | 37.0 | 44.4 | 38.4 | 56.0 |

Mô hình nền, công cụ tìm kiếm và cỡ mẫu đều khác bài báo. Vì vậy nhóm so sánh chiều của hiệu, không so sánh giá trị tuyệt đối.

- Trên bốn bộ hỏi đáp, Search-o1 hơn suy luận trực tiếp, cùng chiều với bài báo. Sau hiệu chỉnh Holm, chưa hiệu nào có ý nghĩa thống kê ở mức 0.05.
- Trên GPQA, kết quả ngược với bài báo. Suy luận trực tiếp đạt 76.0, RAG tiêu chuẩn đạt 74.0, Search-o1 chỉ đạt 68.0.

### HedgeGate (E2–E4)

- **E2, độ hợp lệ của tín hiệu:** Trên GPQA, mật độ từ do dự nhận thức dự báo đoạn đứng ngay trước một truy vấn tự phát với AUROC 0.80 (KTC 95%: 0.60–0.91). Kết quả này chỉ dựa trên 8 đoạn dương. Trên các bộ hỏi đáp, AUROC chỉ đạt 0.54.
- **E3, thí nghiệm can thiệp:** Trên 16 câu GPQA thuộc tập dev, ép tìm kiếm ở chỗ do dự cao có lợi hơn ở chỗ do dự thấp 6.2 điểm. Hiệu này chưa có ý nghĩa thống kê (p = 1.0).
- **E4, thử nghiệm trực tuyến:** Trên 50 câu GPQA, HedgeGate đạt 72%, Search-o1 đạt 68%, bộ kích hoạt ngẫu nhiên đạt 64%. Các chênh lệch chưa có ý nghĩa thống kê. HedgeGate tìm trung bình 1.04 lần mỗi câu, còn Search-o1 chỉ tìm 0.3 lần.

Các ước lượng trên GPQA cùng chiều với giả thuyết của nhóm. Tuy nhiên, cỡ mẫu còn nhỏ nên chưa đủ để xác nhận. Phân tích đầy đủ nằm ở Chương 4 và Chương 5 của báo cáo.

## Chạy lại

**Mã nguồn.** Xem `Code/search_01_develop/README.md`. Tệp này hướng dẫn cài đặt, chạy thử không cần GPU, chạy trên Kaggle và sinh lại bảng số liệu của báo cáo (`bash analysis/finalize.sh`). Khóa API của Kaggle và Serper đặt ngoài thư mục dự án.

**Demo.** Nháy đúp `demo/chay_demo.bat`, hoặc chạy `python demo/app.py`. Trình duyệt mở tại `http://127.0.0.1:8765`. Hướng dẫn chi tiết ở `demo/README.md`. Kịch bản quay video ở `demo/KICH_BAN_VIDEO.md`.

**Báo cáo.** Cần một bản phân phối LaTeX có pdfLaTeX và biblatex. Trong thư mục `report/`:

```bash
pdflatex DoAn
bibtex DoAn
pdflatex DoAn
pdflatex DoAn
```

Với MiKTeX, có thể chạy `latexmk -pdf DoAn`. Tệp `.latexmkrc` gom các tệp phụ khi biên dịch vào thư mục `build/`. Tệp này dùng tùy chọn bibtex riêng của MiKTeX, nên không dùng được với TeX Live.

**Slide.** `report/Slide/SearchO1_HedgeGate.pptx` mở được bằng PowerPoint. Các script Python trong cùng thư mục dựng lại slide và ghi lời thoại vào phần ghi chú của từng slide.

**Bản dịch.** Trong thư mục `docs/Paper translation/`, chạy `pdflatex BanDich_SearchO1` hai lần để cập nhật mục lục.

## Lưu ý về dữ liệu GPQA

Tác giả GPQA đề nghị không công bố câu hỏi của bộ dữ liệu dưới dạng văn bản trên web. Thư mục `data/`, các bản ghi trong `results/` của mã nguồn và tệp `Code_SearchO1_HedgeGate.zip` đều chứa câu hỏi GPQA. Vì vậy không đưa các phần này lên kho công khai. Báo cáo chỉ trích một đoạn vết suy luận trên GPQA, đã lược bỏ câu hỏi và đáp án (Phụ lục B). Demo chỉ hiển thị số liệu của GPQA.

## Giấy phép

Các script gốc của Search-o1 thuộc giấy phép MIT (`Code/search_01_develop/LICENSE_SearchO1_MIT`). Phần mã nhóm viết thêm phục vụ mục đích học tập trong học phần.
