# Hướng dẫn kiểm soát chi phí và tạm dừng dịch vụ

**Dự án:** Sourcia
**Dùng khi:** từ Lab 8 trở đi (khi bắt đầu tạo tài nguyên trên AWS)

> **Lưu ý về số liệu:** giá AWS thay đổi theo region và theo thời gian, nên file này mô tả **cách tính tiền** (theo giờ, theo lượt dùng, cố định) chứ không ghi số tiền cụ thể. Hãy xem trang Pricing của từng dịch vụ và dùng AWS Pricing Calculator để ước tính trước khi tạo.

---

## 1. Ba nhóm chi phí

| Nhóm | Ý nghĩa | Ví dụ | Rủi ro |
|---|---|---|---|
| **Theo lượt dùng** | Không dùng thì không tốn | Lambda, Bedrock, CloudFront, API Gateway | Thấp |
| **Theo giờ** | Tồn tại là tốn, dù không có ai dùng | ALB, NAT Gateway, Fargate task đang chạy, OpenSearch, Aurora đang bật | **Cao** |
| **Cố định hằng tháng / theo dung lượng** | Số tiền nhỏ nhưng chạy mãi | Route 53 hosted zone, Secrets Manager, S3, ECR, CloudWatch Logs | Thấp, nhưng nhớ dọn |

Mục tiêu của bạn: **không để dịch vụ nhóm "theo giờ" chạy khi không làm lab.**

## 2. Bảng tạm dừng từng dịch vụ

Cột "Tạm dừng được không" cho biết có nút dừng thật hay chỉ có thể xóa.

| Dịch vụ | Cách tính tiền | Tạm dừng được không? | Cách dừng | Cách bật lại |
|---|---|---|---|---|
| **ECS Fargate (service)** | Theo giờ mỗi task đang chạy | **Có**, đưa số task về 0 | `desired-count 0` | `desired-count 1` |
| **ALB** | Theo giờ + lượng dữ liệu | **Không**, chỉ xóa được | Xóa ALB | Tạo lại (nên dùng IaC) |
| **NAT Gateway** | Theo giờ + dữ liệu | **Không**, chỉ xóa được | Xóa NAT + giải phóng Elastic IP | Tạo lại |
| **Public IPv4 / Elastic IP** | Theo giờ cho mỗi địa chỉ IPv4 công khai | Xóa/giải phóng | Release Elastic IP không dùng | Cấp lại khi cần |
| **Aurora Serverless v2** | Theo ACU-giờ + dung lượng lưu trữ | **Có** (tự tạm dừng khi MinCapacity = 0, hoặc stop cluster) | Xem mục 3.3 | Tự bật khi có kết nối, hoặc start cluster |
| **OpenSearch (managed domain)** | Theo giờ theo loại instance + EBS | **Không**, chỉ xóa được | Snapshot rồi xóa domain | Tạo lại, nạp lại dữ liệu |
| **OpenSearch Serverless** | Theo OCU-giờ, có mức tối thiểu | **Không**, chỉ xóa collection | Xóa collection | Tạo lại, nạp lại dữ liệu |
| **Lambda** | Theo lượt gọi và thời gian chạy | Không cần | Không gọi thì không tốn | Gọi lại |
| **Lambda Provisioned Concurrency** | Theo giờ | Xóa cấu hình | Xóa provisioned concurrency | Cấu hình lại |
| **Bedrock (on-demand)** | Theo token | Không cần | Không gọi thì không tốn | Gọi lại |
| **CloudFront** | Theo lượt truy cập và dữ liệu | Không cần | Không có truy cập thì gần như 0 | Không cần |
| **Route 53 hosted zone** | Cố định hằng tháng + theo truy vấn | **Không** | Xóa hosted zone nếu bỏ hẳn domain | Tạo lại + cập nhật NS |
| **Secrets Manager** | Cố định mỗi secret mỗi tháng | **Không** | Xóa secret (có thời gian chờ khôi phục) | Tạo lại |
| **S3, ECR** | Theo dung lượng lưu | Không cần | Xóa object/image không dùng | Upload lại |
| **CloudWatch Logs** | Theo dung lượng ghi và lưu | Không cần | Đặt retention (ví dụ 7 ngày) | Không cần |
| **VPC Interface Endpoint** | Theo giờ + dữ liệu | **Không**, chỉ xóa | Xóa endpoint | Tạo lại |

**Tóm tắt dễ nhớ:**
- Dịch vụ **có thể dừng**: ECS (về 0 task), Aurora Serverless v2.
- Dịch vụ **chỉ xóa được** nếu muốn hết tiền theo giờ: ALB, NAT Gateway, OpenSearch, VPC endpoint.
- Dịch vụ **không cần lo**: Lambda, Bedrock, CloudFront (khi không có truy cập).

## 3. Lệnh tạm dừng và bật lại

Giả định bạn đã đặt `AWS_PROFILE=sourcia` (xem Lab 0). Thay tên cluster, service, domain bằng tên bạn đã đặt.

### 3.1 ECS Fargate: đưa về 0 task

```bash
# Tạm dừng
aws ecs update-service --cluster sourcia-cluster --service sourcia-api --desired-count 0

# Bật lại
aws ecs update-service --cluster sourcia-cluster --service sourcia-api --desired-count 1
```

Việc này dừng tiền Fargate nhưng **ALB vẫn tính tiền** nếu còn tồn tại.

### 3.2 ALB và NAT Gateway: xóa nếu không dùng trong nhiều giờ

Dùng Console (EC2, mục Load Balancers) hoặc CLI. Ghi lại cấu hình trước khi xóa, hoặc tốt hơn là mô tả bằng Terraform/CDK để tạo lại bằng một lệnh. Nhớ **release Elastic IP** của NAT Gateway sau khi xóa, vì IP không gắn vào đâu vẫn có thể bị tính phí.

### 3.3 Aurora Serverless v2: tự tạm dừng hoặc stop

**Cách 1: tự tạm dừng khi không có kết nối** (đặt MinCapacity bằng 0):

```bash
aws rds modify-db-cluster \
  --db-cluster-identifier sourcia-db \
  --serverless-v2-scaling-configuration MinCapacity=0,MaxCapacity=2,SecondsUntilAutoPause=300 \
  --apply-immediately
```

Khi không có kết nối, database tự tạm dừng sau khoảng thời gian đã đặt, và tự bật lại khi có kết nối mới (lần đầu sẽ chậm vài chục giây). Tính năng này phụ thuộc phiên bản engine, nên hãy kiểm tra trong tài liệu và Console khi tạo cluster.

**Cách 2: stop cluster:**

```bash
aws rds stop-db-cluster --db-cluster-identifier sourcia-db
aws rds start-db-cluster --db-cluster-identifier sourcia-db
```

Cluster đang stop có thể bị AWS tự động bật lại sau một số ngày, nên đừng quên nó.

**Dù cách nào, phí lưu trữ (storage) vẫn tính.**

### 3.4 OpenSearch: không có nút dừng

```bash
# Xóa domain (nhớ chụp snapshot hoặc có script nạp lại dữ liệu trước)
aws opensearch delete-domain --domain-name sourcia-search
```

Vì ứng viên đang là dữ liệu mẫu, cách đơn giản nhất là có **script nạp lại dữ liệu** (từ Lab 4) để tạo lại index trong vài phút.

### 3.5 Lambda, Bedrock, CloudFront

Không cần làm gì. Chỉ cần chắc chắn **không có vòng lặp** trong code gọi Bedrock hoặc Lambda liên tục (xem mục 5).

## 4. Quy trình kết thúc mỗi buổi làm lab

Làm theo thứ tự, mất khoảng 5 phút:

- [ ] Đưa ECS service về 0 task
- [ ] Nếu hôm nay tạo ALB/NAT/OpenSearch/VPC endpoint mà không dùng tiếp trong vài ngày: **xóa**
- [ ] Kiểm tra Aurora đã tạm dừng hoặc đã stop
- [ ] Vào Console, xem mục **EC2 > Elastic IPs** và **Load Balancers** để chắc không còn gì chạy ngầm
- [ ] Dùng **Tag Editor / Resource Explorer** tìm tài nguyên có tag `Project=sourcia` còn tồn tại
- [ ] Ghi vào file `docs/aws-resources.md` những gì đang còn sống

## 5. Những cách phổ biến làm tốn tiền ngoài ý muốn

| Nguyên nhân | Cách tránh |
|---|---|
| Quên ALB hoặc NAT Gateway | Xem danh sách trong Console sau mỗi buổi |
| Elastic IP không gắn vào đâu | Release ngay |
| Vòng lặp gọi Bedrock/Lambda do lỗi code | Giới hạn số lần retry, đặt giới hạn đồng thời cho Lambda, test với 1-2 JD trước |
| Log quá nhiều | Đặt retention cho CloudWatch Logs (ví dụ 7 ngày), không log toàn bộ nội dung CV/JD |
| Bật nhiều tài nguyên ở nhiều region | Chỉ làm ở một region chính (ngoại lệ: chứng chỉ ACM cho CloudFront ở us-east-1) |
| Lộ access key bị người khác dùng | Dùng IAM Identity Center (Lab 0), không commit key |
| Dữ liệu đi ra Internet hoặc qua NAT nhiều | Giữ lab nhỏ, tránh tải file lớn lặp đi lặp lại |

## 6. Nút khẩn cấp: "tắt hết"

Nếu bạn nhận cảnh báo chi phí bất thường hoặc không chắc cái gì đang chạy:

1. Vào **Billing > Cost Explorer**, nhóm theo **Service** để xem dịch vụ nào đang tốn.
2. Vào Console của dịch vụ đó, **xóa hoặc dừng** tài nguyên.
3. Nếu nghi bị lộ key: vào IAM, **vô hiệu hóa và xóa key** ngay, đổi mật khẩu, kiểm tra CloudTrail.
4. Cần hỗ trợ thì mở case ở AWS Support (gói Basic có hỗ trợ về billing).

## 7. Thói quen tốt về lâu dài

- **Dùng Infrastructure as Code** (Terraform hoặc CDK) để tạo/xóa toàn bộ hạ tầng bằng một lệnh. Đây là cách dọn dẹp tin cậy nhất, và cũng là điểm cộng khi phỏng vấn.
- **Gắn tag** `Project=sourcia` cho mọi tài nguyên.
- **Mỗi lab một nhánh git, mỗi buổi một lần dọn dẹp.**
- Xem Cost Explorer mỗi vài ngày (dữ liệu trễ khoảng 1 ngày).
- Đặt budget thấp (Lab 0) và đừng bỏ qua email cảnh báo.