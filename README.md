# Đề E · Chuyển nhãn phương tiện COCO theo guideline dự án

**Chỉ dựa vào tên lớp nguồn có đủ để nhập và đếm một annotation là một xe?** Một khung COCO mang nhãn `bus` có thể bao một xe riêng lẻ hoặc một vùng crowd. Dự án quy định mỗi nhãn được chấp nhận đại diện cho đúng một xe. Với cùng tên `bus`, bộ chuyển cần kiểm tra thêm cờ crowd và hình học trước khi quyết định.

## Vấn đề và nghiên cứu

- Trong `COCOeval._prepare` và `evaluateImg`, COCO dùng `iscrowd` để đặt cờ ignore và cho phép xử lý ghép dự đoán với vùng crowd theo quy tắc riêng. Đọc thuộc tính này giúp giữ nguyên ý nghĩa của nhãn nguồn. Guideline dự án chọn `review, ignore=true` để bảo toàn box và loại vùng đó khỏi số xe đã xác nhận. [COCO evaluation API](https://github.com/cocodataset/cocoapi/blob/master/PythonAPI/pycocotools/cocoeval.py)
- Trong nhánh `bbox` của `COCO.loadRes`, cạnh phải và cạnh dưới là `x+w` và `y+h`. Hai phương pháp dùng chung phép đổi này trước khi kiểm tra biên. Cách làm giúp truy từng chênh lệch về quyết định chuyển nhãn cụ thể. [COCO annotation API](https://github.com/cocodataset/cocoapi/blob/master/PythonAPI/pycocotools/coco.py)

### Guideline v1

| Điều kiện theo thứ tự xét | Quyết định |
|---|---|
| Box thiếu, không hữu hạn hoặc rộng/cao không dương | `blocked`, ghi lý do và giữ tọa độ khi biểu diễn được |
| `iscrowd=1` | `review`, giữ box, bỏ trống lớp đích, `ignore=true` |
| Cờ crowd chưa rõ | `review`, giữ box và ghi lý do |
| Box vượt biên | `review`, giữ box và lớp ánh xạ để kiểm tra |
| Xe riêng lẻ có box hợp lệ | `converted`, `car → car`, `bus/truck → large_vehicle` |

Box chạm mép vẫn hợp lệ. Baseline dùng cùng phép đổi tọa độ và ánh xạ tên, rồi chấp nhận mỗi annotation có tọa độ biểu diễn được là một xe.

## Dữ liệu và quyền sử dụng

Tập phân tích gồm 60 ảnh COCO 2017 validation. Từ archive COCO trong workspace, chọn ảnh có giấy phép CC BY 2.0 theo metadata COCO, ưu tiên hai ảnh chứa vùng bus crowd, sau đó chọn luân phiên car, bus và truck theo ID tăng dần và bỏ trùng. Tệp [coco_subset.json](data/coco_subset.json) giữ đúng danh sách ảnh, kích thước, nguồn, checksum và toàn bộ annotation thuộc ba lớp, trích từ `instances_val2017.json`. Nhãn nguồn ghi công COCO Consortium theo CC BY 4.0. Ảnh ghi công theo liên kết Flickr và metadata tác giả có sẵn trong tệp dữ liệu. Với 15 ảnh chưa xác minh được tác giả từ trang Flickr, manifest đặt quyền chia sẻ ở trạng thái review. Hai hình demo dùng chung ảnh nguồn 15517 và có ghi công. Gói nộp chứa ảnh nguồn đó cùng metadata của cả 60 ảnh để chạy lại. Ảnh demo có thêm lớp vẽ khung và thông tin quyết định. [Điều khoản COCO](https://cocodataset.org/dataset/termsofuse.htm) · [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/)

Sáu ca kiểm thử tự tạo dùng ID riêng. Đáp án viết tay nằm trong `CASES`. Tập COCO mang vai trò `pool`, ca tự tạo mang vai trò `dev`. Thử nghiệm chỉ dùng metadata và ảnh minh họa, chạy trên CPU.

## Cài đặt và chạy lại

Môi trường đã kiểm tra dùng Python 3.12.10, Pillow 13.0.0 và kernel Jupyter Python 3. Cài Pillow bằng `python -m pip install Pillow==13.0.0`. Mở [demo.ipynb](demo.ipynb) từ thư mục bài nộp, chọn kernel Python và chạy **Restart Kernel and Run All Cells**. Dữ liệu đã lưu cục bộ. Có thể chạy `python lab.py` để tạo CSV, JSON kết quả và hai ảnh demo từ dòng lệnh.

## Đối chứng và kết quả

| Chỉ số | Baseline | Đề xuất |
|---|---:|---:|
| Đã chuyển trên 232 annotation COCO | 232 | 229 |
| Rà soát trên 232 annotation COCO | 0 | 3 |
| Bị chặn trên 232 annotation COCO | 0 | 0 |
| Vùng crowd bị chấp nhận như một xe | 3/3 | 0/3 |
| Box lỗi hình học trên tập COCO | 0/232 | 0/232 |
| Ca kiểm thử khớp đáp án | 3/6 | 6/6 |

Điểm ca biên yêu cầu khớp trạng thái, lớp đích, cờ ignore và mọi tọa độ trong dung sai 1 pixel. Baseline lệch ở crowd, box vượt biên và box rộng bằng 0. Xem [dòng kết quả theo ID](evidence/annotations.csv), [quy tắc chuyển](evidence/mapping.csv) và [tổng hợp](evidence/results.json).

## Phân tích lỗi và bước tiếp theo

Ở ảnh COCO 15517, annotation 900600015517 có lớp nguồn `bus` và cờ crowd. Baseline nhận khung là một `large_vehicle`. Cách đề xuất giữ chính box đó cho người rà soát. Muốn biết có bao nhiêu xe trong vùng, người gán nhãn cần tách từng xe. Chỉ số 0/3 đo khả năng bảo toàn quyết định theo cờ nguồn trên mẫu chọn có chủ đích. Ca nguồn gắn cờ sai cần được kiểm tra thủ công.

## Demo và đóng góp

1. Mở notebook ở phần **Hai annotation cùng lớp bus**. Hỏi người xem hai khung này có đóng góp hai xe vào dữ liệu đích hay không.
2. Chạy ô ảnh crowd và đọc `iscrowd`, trạng thái và ID ngay trên hình. Lọc cùng ID trong CSV để truy quyết định.
3. Chạy ca chạm mép và đối chiếu `[80,10,20,20] → [80,10,100,30]`. Mở bảng kết quả, đọc 3/3 và 0/3 rồi giải thích giới hạn.
### Đóng góp đã có minh chứng

Nhóm **A-052**. Phiếu A ghi nhận lượt rà soát 33 mẫu. Phiếu B ghi nhận lượt rà soát độc lập trên 5 mẫu. Bản xuất ghi mã người đánh giá A và B. Tên và phân công theo thành viên cần nhóm xác nhận.

### Tệp nộp

Repo công khai chứa [cấu hình thử nghiệm](submission.json), [manifest dữ liệu](data_manifest.csv), [bảng ánh xạ](evidence/mapping.csv), [kết quả từng nhãn](evidence/annotations.csv) và [notebook có thể chạy lại](demo.ipynb). Trạng thái `completed` trong cấu hình áp dụng cho PoC tự động và sáu ca kiểm thử. Tiến độ rà soát độc lập được ghi ở phần QC bên dưới.

### Ghi công ảnh demo

- `iscrowd=0` · Naha Bus Terminal, Flickr/kzaral, CC BY 2.0, có thêm khung và chú thích. [Ảnh nguồn](https://www.flickr.com/photos/kzaral/8407007011/)

- `iscrowd=1` · Naha Bus Terminal, Flickr/kzaral, CC BY 2.0, có thêm khung và chú thích. [Ảnh nguồn](https://www.flickr.com/photos/kzaral/8407007011/)

## Trình bày và kết quả QC đã xuất

Mở [bài trình bày ngoại tuyến](Trinh-bay-Lab-E.html) bằng trình duyệt. Trang 3 cho phép chuyển giữa hai nhãn bus và đối chiếu ảnh trước/sau. Hàm `decision()` trong [lab.py](lab.py) thực thi guideline trên metadata COCO. Người làm QC mở ảnh để đánh giá độc lập.

[Bản xuất QC](day16-review.csv) chứa 33 mẫu. Người A đã ghi 33 quyết định, người B đã ghi 5. Trong 5 mẫu có hai phiếu, 3 mẫu đồng thuận và 2 mẫu khác nhau. Cột quyết định cuối còn trống ở cả 33 dòng. Bảng kết quả PoC phía trên phản ánh lần chạy tự động. Phiếu đánh giá trong trình duyệt được lưu trên thiết bị thực hiện QC.

Repo chứa metadata của 60 ảnh và ảnh 15517 dùng cho demo. Notebook và script có thể chạy ngoại tuyến với các tệp này.
