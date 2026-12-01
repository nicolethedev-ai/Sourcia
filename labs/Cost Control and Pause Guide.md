# Kiểm soát chi phí và tạm dừng dịch vụ

**Dự án:** Sourcia
**Dùng khi:** mọi lúc bạn bật, tắt, hay rà soát hạ tầng AWS của dự án.
**Cập nhật theo kiến trúc cuối:** pgvector trên Aurora (không có OpenSearch trên AWS), CloudFront + S3, Route 53 + ACM, Lambda, ECS Fargate + ALB, Secrets Manager.

> **Về số tiền:** giá AWS thay đổi theo region và theo thời điểm. File này mô tả **cách tính tiền** (theo giờ, theo lượt dùng, cố định) và đưa vài con số **ước lượng thô** để bạn hình dung mức độ. Hãy luôn kiểm tra bằng **AWS Pricing Calculator** và **Cost Explorer của chính bạn**. Đừng tin số trong file này như bảng giá.

---

## 1. Năm nguyên tắc

1. **Mặc định là TẮT.** Hạ tầng tính tiền theo giờ chỉ bật khi bạn đang dùng, bằng một lệnh (`demo-up.sh`), và tắt bằng một lệnh (`demo-down.sh`).
2. **Biết rõ từng thứ thuộc nhóm nào** (theo giờ / theo lượt dùng / cố định). Mục 2 là bảng đó.
3. **Đo, đừng đoán.** Sau mỗi buổi chạy `status.sh`; sau 1-2 ngày xem Cost Explorer.
4. **Gắn thẻ mọi thứ** `Project=sourcia` để tìm và dọn được.
5. **Quyền truy cập là một phần của chi phí.** API công khai không có bảo vệ nghĩa là ai cũng gọi được Bedrock bằng tiền của bạn. Ở Sourcia, mật khẩu đặt ngay tại CloudFront.

## 2. Ba nhóm chi phí và từng tài nguyên của Sourcia

| Nhóm | Ý nghĩa | Rủi ro |
|---|---|---|
| **Theo giờ** | Tồn tại là tốn, dù không ai dùng | **Cao**: dễ quên |
| **Theo lượt dùng** | Không dùng thì không tốn | Thấp, trừ khi có vòng lặp |
| **Cố định hằng tháng / theo dung lượng** | Nhỏ nhưng chạy mãi | Thấp, nhưng cộng dồn |

### 2.1 Bảng tài nguyên

| Tài nguyên | Tên | Nhóm | Tạm dừng được không? | Cách tắt | Ghi chú |
|---|---|---|---|---|---|
| **ALB** | `sourcia-alb` | **Theo giờ** | **Không**, chỉ xóa được | `down.sh` | Tạo lại bằng `up.sh` (khoảng vài phút) |
| **Fargate task** (service) | `sourcia-api` | **Theo giờ** | Có (xóa service) | `down.sh` | Một task, 0,5 vCPU, 1 GB, ARM64 |
| **Địa chỉ IPv4 công khai** (ALB và task) | (đi kèm) | **Theo giờ** | Mất khi xóa ALB/task | `down.sh` | Mỗi địa chỉ tính theo giờ |
| **Aurora Serverless v2: tính toán** | `sourcia-db` | **Theo giờ khi hoạt động** | **Có, tự động** (về 0 ACU) | Tự tạm dừng sau 5 phút không có kết nối | Cần `MinCapacity=0` và pool kết nối `min_size=0` |
| **Aurora: lưu trữ + sao lưu** | `sourcia-db` | Cố định (theo dung lượng) | Không | Chỉ hết khi xóa cluster (`db-destroy.sh`) | Dữ liệu mẫu nhỏ nên rất ít |
| **Secrets Manager** (mật khẩu DB do RDS quản lý) | (secret của cluster) | Cố định hằng tháng | Không | Mất khi xóa cluster | Tính theo từng secret |
| **Route 53 hosted zone** | `sourcia.nicolethedev.top` | Cố định hằng tháng | Không | `dns-destroy.sh` | Truy vấn alias tới AWS thường miễn phí |
| **CloudFront** | distribution "Sourcia UI and API" | Theo lượt dùng | Không cần | Không có truy cập thì gần như 0 | Có hạn mức miễn phí; invalidation vượt hạn mức tính phí |
| **CloudFront Function** | `sourcia-basic-auth` | Theo lượt dùng | Không cần | | Có hạn mức miễn phí |
| **S3** (giao diện) | `sourcia-ui-<account>-<region>` | Theo dung lượng | Không cần | `edge-destroy.sh` | Vài file nhỏ |
| **ECR** | `sourcia-api` | Theo dung lượng | Không cần | Chính sách giữ 5 image | Image ARM64 vài trăm MB |
| **Lambda** | `sourcia-parse-jd` (+ `sourcia-score` nếu có) | Theo lượt dùng | Không cần (không tốn khi nhàn rỗi) | | **Không bật Provisioned Concurrency** |
| **Bedrock** | trích xuất JD, embedding | Theo lượt dùng (theo token) | Không cần | | Mỗi lần tìm kiếm có vài lần gọi |
| **CloudWatch Logs** | `/ecs/sourcia-api`, `/aws/lambda/sourcia-*` | Theo dung lượng | Không cần | Lưu 7 ngày | Đặt retention từ đầu |
| **SSM Parameter Store** (SecureString tiêu chuẩn) | `/sourcia/*` | **Miễn phí** | | | |
| **ACM** (2 chứng chỉ công khai) | | **Miễn phí** | | | Gia hạn tự động nếu bản ghi xác thực còn |
| **IAM, security group, cluster ECS, target group, task definition, OIDC** | | **Miễn phí** | | | |
| **NAT Gateway** | **không dùng** | Theo giờ (đắt) | Chỉ xóa được | | Cố ý tránh bằng subnet công khai + security group chặt |
| **OpenSearch trên AWS** | **không dùng** | Theo giờ (đắt nhất) | Chỉ xóa được | | Thay bằng pgvector trong Aurora |

### 2.2 Khi mọi thứ đang "tắt", vẫn còn gì tính tiền?

Không phải **0**. Phần còn lại là các khoản **cố định nhỏ**: vùng Route 53, secret của Aurora, lưu trữ và sao lưu Aurora, một ít S3/ECR/CloudWatch. Ước lượng thô: **vài chục cent đến khoảng một vài đô mỗi tháng**. Đó là chi phí để giữ trang web và dữ liệu sẵn sàng bật lại. Nếu bạn thấy hóa đơn lớn hơn nhiều khi "tắt hết", có thứ bạn quên (mục 6).

### 2.3 Khi bật, tốn bao nhiêu mỗi giờ?

Các khoản theo giờ khi `demo-up.sh` đang chạy (ước lượng thô theo bảng giá thường gặp ở một số region, **hãy tự kiểm tra**):

| Thành phần | Ghi chú |
|---|---|
| ALB | cố định theo giờ, cộng thêm phần theo lưu lượng |
| Địa chỉ IPv4 công khai | khoảng ba địa chỉ (hai của ALB, một của task) |
| Fargate task | theo vCPU-giờ và GB-giờ |
| Aurora | chỉ khi có kết nối; ACU-giờ |

Cộng lại thường **vài cent mỗi giờ**, nên một buổi vài giờ chỉ tốn khoảng dưới một đô. Cách tính của bạn: *chi phí buổi = giờ bật × tổng đơn giá theo giờ + Bedrock + phần cố định chia theo ngày*.

## 3. Ba chế độ vận hành

| Chế độ | Trạng thái | Chi phí | Khi nào chọn |
|---|---|---|---|
| **1. Tắt hẳn** (mặc định) | Giao diện tĩnh mở được (sau mật khẩu), API lỗi 502, Aurora tạm dừng | Chỉ phần cố định ở mục 2.2 | Khi không cần demo |
| **2. Bật theo buổi** (**khuyến nghị**) | `demo-up.sh` trước buổi phỏng vấn khoảng 30 phút; `demo-down.sh` sau | Vài chục cent đến khoảng một đô mỗi buổi + phần cố định | Demo trực tiếp khi cần |
| **3. Bật 24/7** | ALB + task chạy liên tục | Cỡ **40-60 USD mỗi tháng** (ước lượng thô, chưa tính Aurora hoạt động liên tục) | Chỉ khi có lý do rõ |

Ghi chế độ bạn chọn và lý do vào `docs/aws-resources.md`.

**Phương án không tốn thêm tiền:** README có ảnh chụp, video demo quay sẵn (Lab 14), và bản chạy local bằng Docker Compose (chỉ tốn Bedrock).

## 4. Quy trình vận hành

### 4.1 Đầu buổi (bật)

```bash
export AWS_PROFILE=sourcia
export AWS_REGION=<region hạ tầng>
export BEDROCK_REGION=<region Bedrock>
export BEDROCK_MODEL_ID=<ID model>
export LAMBDA_REGION=<region Lambda>
aws sso login --profile sourcia

./infra/runbook/preflight.sh      # miễn phí: kiểm tra điều kiện
./infra/runbook/demo-up.sh        # BẮT ĐẦU TÍNH TIỀN THEO GIỜ
```

**Đặt báo thức** ngay (2 giờ là hợp lý). Ghi giờ bật vào nhật ký (`docs/aws-resources.md`).

### 4.2 Cuối buổi (tắt), không bỏ bước nào

```bash
./infra/runbook/demo-down.sh      # xóa service, bản ghi api-origin, ALB; rồi chạy status.sh
./infra/lab10/db-status.sh        # ACU phải về 0 sau khoảng 5-10 phút
```

Danh sách kiểm tra:

- [ ] `status.sh`: **không** có ALB, service không tồn tại hoặc `desired=0`, không có task
- [ ] NAT Gateway và Elastic IP: **trống**
- [ ] Aurora: ACU về 0 (hoặc đã xử lý theo mục 6)
- [ ] Đã tắt báo thức
- [ ] Đã ghi giờ tắt vào nhật ký

### 4.3 Sáng hôm sau (1 phút)

Mở **Cost Explorer**, nhóm theo **Dịch vụ**, xem hôm qua. Không có dòng ELB, ECS, VPC (IPv4) ngoài những giờ bạn đã bật. Nếu có, chạy `status.sh` ngay.

### 4.4 Ngày phỏng vấn

| Mốc | Việc |
|---|---|
| T-60 phút | `preflight.sh` (miễn phí) để chắc không thiếu gì |
| T-30 phút | `demo-up.sh`, xem `check_domain` và `smoke_remote` xanh |
| T-5 phút | Gọi một request làm nóng Aurora (nếu cần), mở sẵn trang demo và video dự phòng |
| T+60 phút | `demo-down.sh` rồi `status.sh` |

## 5. Hai câu lệnh quan trọng nhất

```bash
./infra/lab9/status.sh            # liệt kê mọi thứ tính tiền theo giờ trong region hiện tại
```

```bash
# Tìm mọi tài nguyên có thẻ Project=sourcia (chạy ở cả hai region liên quan)
for r in us-east-1 $AWS_REGION; do
  echo "== $r =="
  aws resourcegroupstaggingapi get-resources --region $r \
    --tag-filters Key=Project,Values=sourcia \
    --query 'ResourceTagMappingList[].ResourceARN' --output text | tr '\t' '\n'
done
```

Lưu ý: một số tài nguyên không gắn thẻ được hoặc không hiện ở đây, nên hãy kết hợp với `status.sh` và Console.

## 6. Những cái bẫy chi phí (đã gặp trong dự án này)

| Bẫy | Biểu hiện | Cách phòng |
|---|---|---|
| **Pool kết nối giữ cho Aurora "thức"** | ACU không bao giờ về 0 khi API chạy | Pool của LangGraph `min_size=0`, `max_idle=60` (Lab 10). Không có tiến trình nào khác giữ kết nối. Nếu vẫn thức: `aws rds stop-db-cluster` (tự bật lại sau 7 ngày, đừng quên) |
| **Quên ALB** | Hóa đơn tăng đều | `demo-down.sh` + `status.sh` mỗi buổi; báo thức |
| **Địa chỉ IPv4 công khai bị bỏ quên** | Dòng VPC trong hóa đơn | Chúng mất theo ALB/task; kiểm tra Elastic IP trong `status.sh` |
| **NAT Gateway** | Đắt và tính theo giờ | Dự án **không dùng**; nếu thấy trong `status.sh` là có người tạo nhầm |
| **Task khởi động lại liên tục** (bản lỗi) | Log đầy, Fargate tốn | Circuit breaker của ECS (đã bật); xem `describe-services events` |
| **Vòng lặp gọi Bedrock/Lambda** | Dòng Bedrock tăng đột ngột | `maxTokens` cố định, retry có giới hạn, test dùng đối tượng giả, chạy thử với `--limit` nhỏ |
| **Log lưu mãi** | CloudWatch tăng dần | Đặt retention 7 ngày ngay khi tạo nhóm log |
| **Image tích tụ trong ECR** | Lưu trữ tăng | Chính sách chỉ giữ 5 image |
| **Provisioned Concurrency của Lambda** | Tính theo giờ dù không dùng | **Không bật** |
| **Tài nguyên ở hai region** | "Sao ở đây lại có Lambda?" | Một region hạ tầng + một region Bedrock được ghi rõ; kiểm tra cả hai khi dọn |
| **Vùng Route 53 và secret** | Khoản cố định "bí ẩn" | Có trong bảng mục 2; chỉ hết khi xóa |
| **Gọi API công khai không bảo vệ** | Bedrock bị gọi bởi người lạ | Mật khẩu ở CloudFront, ALB chỉ nhận CloudFront; đừng bỏ các lớp này |
| **Làm mới CloudFront quá nhiều** | Phí invalidation | Chỉ làm mới vài đường dẫn khi triển khai giao diện |

## 7. Rào chắn bắt buộc phải có

| Rào chắn | Cách làm | Ghi chú |
|---|---|---|
| **AWS Budget hằng tháng** | Billing → Budgets, ngưỡng thấp (ví dụ 10-20 USD), gửi email | **Chỉ cảnh báo, không tự dừng** |
| **Budget "zero spend"** | Cảnh báo ngay khi có chi phí vượt phần miễn phí | Hữu ích giai đoạn đầu |
| **Cost Anomaly Detection** (tùy chọn) | Billing → Cost Anomaly Detection | Phát hiện chi phí đột biến theo dịch vụ |
| **Thẻ phân bổ chi phí** | Kích hoạt thẻ `Project` trong Billing → Cost allocation tags (mất tới 24 giờ) | Để lọc Cost Explorer theo dự án |
| **IAM tối thiểu** | Role task/Lambda/CI chỉ có đúng quyền cần | Giảm thiệt hại nếu bị lợi dụng |
| **Giới hạn hạ tầng** | Một task, ACU tối đa nhỏ, timeout rõ ràng | Giới hạn "bán kính nổ" của lỗi |
| **Không mở API công khai** | Xem nguyên tắc 5 | |

## 8. Khi có cảnh báo chi phí bất thường

1. **Đừng hoảng.** Chạy `./infra/lab9/status.sh` trước.
2. Mở **Cost Explorer**, nhóm theo **Dịch vụ**, chọn hôm nay và hôm qua. Dịch vụ nào tăng?
3. Xử lý theo dịch vụ:
   - **ELB / ECS / VPC (IPv4):** `./infra/lab9/down.sh`.
   - **RDS:** `./infra/lab10/db-status.sh`; nếu ACU > 0 mà không ai dùng, tìm tiến trình đang giữ kết nối; có thể `aws rds stop-db-cluster`.
   - **Bedrock:** xem log để tìm vòng lặp hoặc người gọi lạ; kiểm tra CloudFront có đang chặn bằng mật khẩu không; xoay mật khẩu nếu nghi bị lộ.
   - **NAT Gateway / Elastic IP:** xóa/giải phóng ngay (không thuộc kiến trúc của dự án).
4. **Nếu nghi lộ thông tin đăng nhập:** vô hiệu hóa và xóa khóa ngay trong IAM, đổi mật khẩu, xem CloudTrail.
5. Ghi sự cố vào nhật ký (`docs/aws-resources.md`): nguyên nhân, cách khắc phục, cách phòng lần sau.
6. Cần hỗ trợ về hóa đơn: mở case trong AWS Support (gói cơ bản có hỗ trợ về thanh toán).

## 9. Kết thúc dự án: xóa theo đúng thứ tự

Thứ tự quan trọng vì các thứ phụ thuộc nhau:

```bash
./infra/lab9/down.sh                 # 1. ALB và service
./infra/lab11/edge-destroy.sh        # 2. CloudFront, S3, SSM (xóa distribution mất 10-15 phút)
./infra/lab12/dns-destroy.sh         # 3. Vùng DNS và chứng chỉ (sau khi đã xóa distribution)
#   rồi xóa bản ghi NS "sourcia" ở tên miền cha (tránh chiếm quyền subdomain)
./infra/lab10/db-destroy.sh          # 4. Aurora và secret của nó (dữ liệu mất, seed lại được)
```

Sau đó dọn phần còn lại theo mục "Xóa hoàn toàn" của Lab 8, 9, 10: ECR, nhóm log, cluster, target group, security group, IAM role, Lambda `sourcia-*`. Kiểm tra bằng lệnh theo thẻ ở mục 5, rồi **1-2 ngày sau** xem lại Cost Explorer để chắc chi phí về mức mong muốn.

## 10. Câu hỏi thường gặp

| Câu hỏi | Trả lời |
|---|---|
| ALB có "tạm dừng" được không? | Không. Chỉ xóa được, nên có script tạo lại nhanh. |
| Aurora đang tạm dừng có tốn tiền không? | Không tốn tiền tính toán; **vẫn tốn lưu trữ và sao lưu** (cố định, nhỏ). |
| Vì sao request đầu tiên rất chậm? | Aurora đang tạm dừng và cần khoảng chục giây để thức dậy. Là đánh đổi có chủ ý. |
| Vì sao tắt hết mà hóa đơn vẫn lớn hơn 0? | Các khoản cố định ở mục 2.2. Nếu lớn hơn nhiều, có thứ bị quên: chạy lệnh ở mục 5. |
| Lambda có cần tạm dừng không? | Không: không tốn tiền khi nhàn rỗi. |
| Có cần xóa CloudFront và S3 khi không dùng không? | Không bắt buộc (gần như miễn phí khi nhàn rỗi). Xóa khi kết thúc dự án. |
| Giữ API 24/7 để nhà tuyển dụng tự thử được không? | Được (chế độ 3), nhưng tốn cỡ vài chục USD mỗi tháng. Cân nhắc chế độ 2 kèm video demo. |
| Có nên thêm WAF? | Chỉ khi mở cho nhiều người; WAF tính phí cố định hằng tháng. Với demo, mật khẩu ở CloudFront và Budget là đủ. |

## 11. Rà soát hằng tháng (5 phút)

- [ ] Cost Explorer theo dịch vụ: có khoản nào không giải thích được không?
- [ ] `status.sh` và lệnh theo thẻ: không có gì lạ
- [ ] Budget và cảnh báo vẫn hoạt động (email còn đúng)
- [ ] Chứng chỉ ACM còn `ISSUED`, bản ghi xác thực còn trong DNS
- [ ] Mật khẩu giao diện và token origin: có cần xoay vòng không?
- [ ] `docs/aws-resources.md` khớp với thực tế