| Truy vấn | Hạng | Ứng viên | Headline | Điểm | Hợp lý? |
|---|---|---|---|---|---|
| Python LLM... | 1 | Phạm Giang Dũng |Data Engineer |0.559 |Một phần|
| | 2 |Nguyễn Minh Anh |Senior AI Engineer |0.552 |Có|
| | 3 |Vũ Dũng Giang |Data Engineer |0.550 |Một phần|
| Java Go... | 1 |Trần Vy Bình |Backend Developer |0.561 |Có|
| | 2 |Nguyễn Trang Vy |Frontend Developer |0.556 |Không|
| | 3 |Đặng Giang Vy |Frontend Developer |0.556 |Không|
| React TypeScript | 1 |Bùi Anh Khôi|Frontend Developer |0.609 |Có|
| | 2 |Đặng Giang Vy |Frontend Developer |0.603 |Có|
| | 3 |Hoàng Minh Trang |Frontend Developer |0.603 |Có|
| Terraform... | 1 |Vũ Phương Trang|DevOps Engineer |0.564 |Có|
| | 2 |Nguyễn Nam Hà |DevOps Engineer |0.558 |Có|
| | 3 |Hoàng Mai Linh |DevOps Engineer |0.557 |Có|


Câu hỏi quan sát (ghi câu trả lời của bạn)
1. Với truy vấn về AI/LLM, Vũ Đức Khải (chức danh Senior AI Engineer nhưng chỉ làm khoảng 1,5 năm) xếp hạng thế nào? Nếu JD yêu cầu tối thiểu 3 năm, người này có đáng ở top không? Vector search có cách nào biết điều đó không?
2. Phạm Gia Huy có xuất hiện không? Vì sao?
3. Điểm số (score) có phải là "phần trăm phù hợp" không? Hãy nhìn khoảng cách giữa hạng 1 và hạng 10. (Gợi ý: với cosine trong OpenSearch, điểm được quy về khoảng 0 đến 1 và thường dồn gần nhau. Dùng nó để so thứ hạng, đừng đọc như phần trăm.)
4. Khi lọc --location "Hà Nội", danh sách có đủ k người không? Người xếp đầu có đổi không?
5. Có ứng viên nào đáng lẽ phải xuất hiện nhưng bị thiếu, hoặc người không liên quan lại xuất hiện không?


Câu 1: Khải xếp hạng thế nào? Bảng của bạn chỉ có top 3 nên mình không biết thứ hạng thật. Để xem, chạy python -m scripts.try_search "Python LLM vector search AWS" -k 40 rồi tìm dòng có tên Khải. Nhưng câu trả lời về nguyên tắc thì chắc chắn từ code: văn bản dùng để tạo embedding không chứa ngày tháng nào, nên vector search hoàn toàn không biết ai làm 6 năm, ai làm 1,5 năm. Khải và Minh Anh có kỹ năng giống nhau nên gần như không phân biệt được. Đó là việc của Lab 5.


Câu 2: Phạm Gia Huy. Không có trong kết quả vì không được lập chỉ mục: hồ sơ trống nên không có gì để tạo embedding (script in dòng “Bỏ qua”). Hệ quả thiết kế: người có hồ sơ sơ sài vô hình với vector search. Lab 6 sẽ phải quyết định xử lý nhóm này.


Câu 3: Điểm số. Không phải phần trăm. Điểm của bạn nằm trong khoảng 0,55-0,61, và top 3 sát nhau gần như sát nút: truy vấn 1 là 0,559 / 0,552 / 0,550, truy vấn 2 là 0,561 / 0,556 / 0,556 (hạng 2 và 3 hòa ở 3 chữ số thập phân). Chênh lệch cỡ đó nằm trong vùng nhiễu nên đừng tin thứ tự giữa 3 người này.


Câu 4: Lọc theo thành phố. Bạn chưa dán kết quả nên mình không kết luận được. Chạy thử --location "Hà Nội" -k 5; nếu có từ 5 ứng viên ở Hà Nội thì phải ra đủ 5 người.


Câu 5: Có kết quả không hợp lý không? Có, và đây là phần đáng chú ý nhất:
Truy vấn “Java Go microservices Kafka”: hạng 2 và 3 là Frontend Developer mà bạn đánh dấu “Có”. Mình nghĩ nên đổi thành “Không”, vì React/TypeScript/CSS không phải Java/Go/Kafka. Ngoài ra điểm cao nhất của truy vấn này chỉ 0,561, trong khi truy vấn React đạt 0,609. Điểm thấp cho thấy cả danh sách chỉ khớp yếu.
Truy vấn 1: Data Engineer đứng hạng 1 và 3, còn Minh Anh (có đủ Python, LLM, Vector Search, AWS) ở hạng 2. Data Engineer chỉ khớp một phần (Python, AWS), nên mình đánh giá “Một phần” thay vì “Có”.

