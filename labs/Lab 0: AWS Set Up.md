# Lab 0: Chuẩn bị AWS an toàn

**Dự án:** Sourcia
**Thời gian:** khoảng 45-60 phút
**Chi phí:** gần như 0 đồng (lab này chỉ cài đặt, chưa tạo tài nguyên tính tiền)
**Học được:** bảo vệ tài khoản, đặt cảnh báo chi phí, dùng AWS CLI

---

## Mục tiêu

Sau lab này bạn có:

- [ ] Tài khoản AWS đã bật MFA
- [ ] Cảnh báo chi phí gửi email khi tiêu quá ngân sách
- [ ] Một user dùng hằng ngày (không dùng tài khoản root)
- [ ] AWS CLI chạy được, lệnh `aws sts get-caller-identity` trả về kết quả

## Khái niệm cần biết (đọc 2 phút)

| Thuật ngữ | Hiểu đơn giản |
|---|---|
| **Root user** | Tài khoản gốc tạo bằng email lúc đăng ký, có toàn quyền và không thể bị giới hạn. Chỉ dùng để cài đặt ban đầu, sau đó cất đi. |
| **MFA** | Bước xác thực thứ hai (mã từ ứng dụng trên điện thoại), chặn người khác đăng nhập dù biết mật khẩu. |
| **IAM Identity Center** | Cách đăng nhập hiện đại: đăng nhập bằng trình duyệt, nhận quyền tạm thời, không phải giữ access key lâu dài. |
| **Region** | Khu vực đặt tài nguyên (ví dụ Singapore). Tài nguyên ở region nào thì nằm ở đó. |
| **AWS CLI** | Công cụ gõ lệnh để điều khiển AWS từ máy bạn. |

---

## Bước 1: Tạo tài khoản AWS (bỏ qua nếu đã có)

1. Vào https://aws.amazon.com và chọn **Create an AWS Account**.
2. Điền email, tên tài khoản, mật khẩu.
3. Nhập thông tin liên hệ và thẻ thanh toán (AWS yêu cầu thẻ để xác minh).
4. Xác minh số điện thoại, chọn gói hỗ trợ **Basic (miễn phí)**.

> Chính sách free tier và credit cho tài khoản mới thay đổi theo thời gian. Hãy đọc trang Free Tier trong Billing console để biết chính xác tài khoản của bạn được gì và giới hạn gì.

## Bước 2: Bật MFA cho root user

1. Đăng nhập AWS Console bằng **Root user** (email đăng ký).
2. Bấm tên tài khoản ở góc phải trên, chọn **Security credentials**.
3. Mục **Multi-factor authentication (MFA)**, chọn **Assign MFA device**.
4. Chọn **Authenticator app** (Google Authenticator, Authy...) hoặc **Passkey**.
5. Quét mã QR, nhập 2 mã liên tiếp để xác nhận.

**Kiểm tra:** đăng xuất rồi đăng nhập lại, AWS phải hỏi mã MFA.

> Lưu mã khôi phục hoặc sao lưu ứng dụng authenticator. Mất thiết bị MFA mà không có bản sao sẽ rất phiền để lấy lại tài khoản.

## Bước 3: Đặt cảnh báo chi phí (rất quan trọng)

Làm bước này **trước khi tạo bất kỳ tài nguyên nào**.

### 3.1 Bật nhận cảnh báo

1. Vào **Billing and Cost Management**, chọn **Billing preferences**.
2. Bật **Receive AWS Free Tier alerts** và **Receive CloudWatch billing alerts** (nếu có), nhập email của bạn.
3. Lưu lại.

### 3.2 Tạo Budget

1. Trong Billing, chọn **Budgets**, rồi **Create budget**.
2. Chọn **Use a template (simplified)**.
3. Tạo **hai** budget:
   - **Zero spend budget:** báo ngay khi phát sinh chi phí vượt phần miễn phí.
   - **Monthly cost budget:** nhập số tiền, ví dụ **10 USD**, nhập email nhận cảnh báo.
4. Bấm **Create budget**.

**Kiểm tra:** budget hiện trong danh sách và email của bạn đã được gắn vào.

> Budget chỉ **cảnh báo**, không tự dừng tài nguyên. Vì vậy thói quen quan trọng nhất là xóa tài nguyên sau mỗi lab.

## Bước 4: Tạo user dùng hằng ngày bằng IAM Identity Center

Mục tiêu: từ giờ không đăng nhập bằng root nữa.

### 4.1 Chọn region chính

Ở góc phải trên của Console, chọn region. Gợi ý: **Asia Pacific (Singapore) `ap-southeast-1`** vì gần Việt Nam.

> Không phải model Bedrock nào cũng có ở mọi region. Ở Lab 2 bạn sẽ kiểm tra model nào dùng được. Nếu thiếu, có thể dùng `us-east-1` hoặc `us-west-2`.

### 4.2 Bật IAM Identity Center

1. Tìm **IAM Identity Center** trong thanh tìm kiếm, bấm **Enable**.
2. Nếu hỏi, chọn tạo **organization instance** (mặc định cho tài khoản cá nhân).

### 4.3 Tạo user

1. Trong IAM Identity Center, chọn **Users**, rồi **Add user**.
2. Nhập tên đăng nhập (ví dụ `nicole`), email, họ tên.
3. Bạn sẽ nhận email mời để đặt mật khẩu. Làm theo và **bật MFA** cho user này khi được hỏi.

### 4.4 Cấp quyền

1. Chọn **Permission sets**, rồi **Create permission set**.
2. Chọn **Predefined permission set**, chọn **AdministratorAccess** (phục vụ học tập; sau này thu hẹp quyền khi làm dự án thật).
3. Chọn **AWS accounts**, tick tài khoản của bạn, bấm **Assign users or groups**.
4. Chọn user vừa tạo và permission set **AdministratorAccess**, rồi **Submit**.

### 4.5 Ghi lại địa chỉ đăng nhập

Ở trang chủ IAM Identity Center có **AWS access portal URL**, dạng `https://d-xxxxxxxxxx.awsapps.com/start`. **Copy lại**, bạn sẽ cần ở bước 6.

**Kiểm tra:** đăng xuất khỏi root, mở access portal URL, đăng nhập bằng user vừa tạo và vào được Console.

## Bước 5: Cài AWS CLI v2

**Windows:** tải file `.msi` từ trang AWS CLI chính thức, chạy cài đặt.

**macOS:** tải file `.pkg` từ trang chính thức, chạy cài đặt (hoặc `brew install awscli`).

**Linux:**

```bash
curl "https://awscli.amazonaws.com/awscli-exe-linux-x86_64.zip" -o "awscliv2.zip"
unzip awscliv2.zip
sudo ./aws/install
```

**Kiểm tra** (mở terminal mới):

```bash
aws --version
```

Kết quả dạng `aws-cli/2.x.x ...` là thành công.

## Bước 6: Kết nối CLI với tài khoản

```bash
aws configure sso
```

Trả lời lần lượt:

| Câu hỏi | Điền |
|---|---|
| SSO session name | `sourcia` |
| SSO start URL | Access portal URL ở bước 4.5 |
| SSO region | Region nơi bạn bật IAM Identity Center (ví dụ `ap-southeast-1`) |
| SSO registration scopes | Nhấn Enter (giữ mặc định) |

Trình duyệt sẽ mở, bạn đăng nhập và bấm **Allow**. Quay lại terminal:

| Câu hỏi | Điền |
|---|---|
| Chọn account và role | Chọn tài khoản của bạn, role `AdministratorAccess` |
| Default client Region | `ap-southeast-1` |
| Default output format | `json` |
| Profile name | `sourcia` |

## Bước 7: Kiểm tra cuối

Đăng nhập và kiểm tra:

```bash
aws sso login --profile sourcia
aws sts get-caller-identity --profile sourcia
```

Kết quả sẽ giống thế này (ID tài khoản của bạn sẽ khác):

```json
{
    "UserId": "AROA...:nicole",
    "Account": "123456789012",
    "Arn": "arn:aws:sts::123456789012:assumed-role/AWSReservedSSO_AdministratorAccess_.../nicole"
}
```

Để khỏi gõ `--profile` mỗi lần, đặt profile mặc định cho phiên terminal:

```bash
# macOS / Linux
export AWS_PROFILE=sourcia

# Windows PowerShell
$env:AWS_PROFILE = "sourcia"
```

---

## Checklist hoàn thành Lab 0

- [ ] Root user đã bật MFA
- [ ] Đã có Budget (zero spend + monthly) và email cảnh báo
- [ ] Đã có user IAM Identity Center có MFA, đăng nhập được Console
- [ ] `aws --version` chạy được
- [ ] `aws sts get-caller-identity --profile sourcia` trả về kết quả

## Quy tắc an toàn cho các lab sau

1. **Không dùng root** để làm việc hằng ngày.
2. **Không commit** access key, mật khẩu, file `.env` lên GitHub. Thêm vào `.gitignore` ngay từ đầu:
   ```
   .env
   *.pem
   .aws/
   ```
3. **Gắn tag** `Project=sourcia` cho mọi tài nguyên tạo ra, để dễ tìm và dọn.
4. **Xóa tài nguyên sau mỗi lab** ở giai đoạn B. Ghi lại danh sách tài nguyên đã tạo.
5. **Kiểm tra chi phí mỗi vài ngày** ở Billing, mục **Cost Explorer** (dữ liệu có độ trễ khoảng 1 ngày).
6. Nếu lỡ lộ access key, vào IAM, **vô hiệu hóa và xóa key ngay**.

## Lỗi thường gặp

| Triệu chứng | Cách xử lý |
|---|---|
| `aws: command not found` | Mở lại terminal mới; kiểm tra CLI đã cài và nằm trong PATH. |
| Không thấy tùy chọn Enable IAM Identity Center | Kiểm tra bạn đang ở đúng region và đăng nhập bằng root hoặc quyền đủ lớn. |
| `The SSO session ... has expired` | Chạy lại `aws sso login --profile sourcia`. |
| `Unable to locate credentials` | Chưa đặt `AWS_PROFILE` hoặc quên `--profile sourcia`. |
| Không nhận được email mời của Identity Center | Kiểm tra thư mục spam; có thể gửi lại lời mời từ trang user. |

## Câu hỏi tự kiểm tra

1. Vì sao không nên dùng root user hằng ngày?
2. AWS Budget có tự tắt tài nguyên khi vượt ngân sách không?
3. Dùng IAM Identity Center khác gì so với tạo access key cố định?

*(Đáp án: 1. Root có toàn quyền và không giới hạn được, bị lộ là mất cả tài khoản. 2. Không, chỉ gửi cảnh báo. 3. Identity Center cấp quyền tạm thời qua đăng nhập trình duyệt, không có khóa lâu dài để lộ.)*

---

**Tiếp theo:** Lab 1, FastAPI + Docker.