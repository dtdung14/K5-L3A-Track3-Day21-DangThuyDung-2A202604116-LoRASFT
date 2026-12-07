# LAB 21 · Báo cáo (1 trang)

Nhóm: Đặng Thuỳ Dung (cá nhân) · Máy: Colab T4 (train, so sánh, export) + CPU laptop (mask audit) · Adapter: live do nhóm train
Đường: LogiX · Model: Qwen/Qwen3-0.6B
Repo: K5-L3A-Track3-Day21-DangThuyDung-2A202604116-LoRASFT · Thành viên và đóng góp: xem `TEAM.md`
Link adapter / GGUF: https://drive.google.com/drive/folders/1nS3Fem0I9kewRCJgx3FPupLVi0SnGUcz?usp=sharing (adapter `n21-lora/`, `n21-f16.gguf`, `n21-Q8_0.gguf`, `n21-Q4_K_M.gguf`) · Công cụ AI đã dùng: Claude Code (Claude Opus 5.5)

## 1 · Mask audit
Mỗi dòng train chỉ tính loss trên quyết định cuối `<tool_call>…</tool_call><|im_end|>` (37 / 1194 token ≈ 3.1% ở dòng mẫu A-0002; 3.1% trên toàn bộ 1040 dòng). System prompt, câu của user, các tool call trước và mọi tool result chỉ là context: tool result là lời của database chứ không phải của model, train lên nó sẽ dạy model tự bịa observation. Script cũng xác nhận prompt lúc inference là prefix của text lúc train, điều mà render cả trajectory một lần không đảm bảo (chỉ 1/4 lượt).

## 2 · Train
Config: LoRA r=16, α=32, target all-linear, lr 2e-4, 1 epoch, fp16 (T4) · 10,092,544 / 606,142,464 tham số train (1.67%) · rows: 1040 (1058 trajectory → 782 sau lọc verdict → 727 sau khử trùng → 1040 dòng, mỗi quyết định một dòng; 34,400 / 1,118,648 token mang loss = 3.1%) · thời gian: 12.4 phút.
Loss: 0.645 (step 5) → 0.004 (step 130), train_loss trung bình 0.0599.
Loss xuống dưới 0.02 ngay từ khoảng step 30 vì phần mang loss ngắn và có định dạng rất lặp lại, nên nó chỉ cho thấy model chép lại được câu trả lời mẫu trên dữ liệu train. Nó không nói model có chọn đúng tool, đúng tham số và đi đủ các bước trên task dev chưa thấy hay không; câu đó chỉ bước 3 (chạy tool thật, đọc state cuối) trả lời được.

## 3 · Base vs adapted trên cùng dev task / benchmark item IDs (k = 3)

60 task dev contract tool + 60 task dev contract SQL, mỗi task 3 lượt, temperature 0.7, tất cả run `live`.

| | prompt | pass^k | tokens / solved |
|---|---|---|---|
| base (prompt tốt nhất) | few | 0.27 | 13283 |
| adapted | zero | 0.95 | 3451 |
| regression: contract còn lại | base → adapted | 0.17 → 0.32 | |

Chi tiết (`results/summary.md`): base zero pass^k 0.07; prompt tok/call: base few 1920, adapted zero 1055; SQL format hợp lệ: base 0.68 → adapted 0.97.

Kết luận: Có. Trên contract tool (contract được train), adapter chạy prompt zero đạt pass^3 0.95 so với 0.27 của prompt tốt nhất của base (few-shot; base zero chỉ 0.07), trên cùng 60 task dev và cùng k = 3. Adapter cũng rẻ hơn: prompt mỗi call 1055 token thay vì 1920 vì không cần ví dụ, và 3451 token / task giải được so với 13283. Lỗi chính của base few là dừng sớm, không thực hiện hành động cuối (23 lượt không đổi xe, 11 lượt không huỷ lô, 9 lượt không tạo ticket); adapted đi trung bình 3.1 lượt/episode so với 2.04 và chỉ còn 4 lượt hỏng. Regression trên SQL (contract không train, cùng prompt few-shot) không giảm mà tăng 0.17 → 0.32; phần lớn mức tăng đến từ format: lượt hỏng vì sai khối ```sql``` giảm từ 58 xuống 5 trên 180, còn lỗi sai kết quả truy vấn vẫn nhiều (ví dụ "30 vs 3 dòng" tăng 18 → 27). Vì vậy adapter không làm hỏng SQL ở phép đo này, nhưng cũng không làm model viết SQL đúng hơn về nội dung.

## 4 · Export
30 task dev đầu tiên (contract tool), k = 3, llama.cpp b12977, chat template nằm trong GGUF (4168 ký tự).

| file | MB | pass^k |
|---|---|---|
| trước export (HF) | — | 0.97 |
| n21-f16.gguf | 1198.2 | 1.00 |
| n21-Q8_0.gguf | 639.4 | 1.00 |
| n21-Q4_K_M.gguf | 396.7 | 0.90 |

Chat template nằm trong GGUF (4168 ký tự) và cả ba file đều được chạy lại trên cùng 30 task dev. f16 và Q8_0 không mất điểm (1.00 so với 0.97 trước export; chênh 1 task trên 30 với temperature 0.7 và backend khác nên xem là nhiễu, không phải cải thiện), còn Q4_K_M giảm xuống 0.90 (khoảng 2 task) đổi lại file nhỏ hơn 3 lần so với f16. Nếu cần file nhỏ mà giữ điểm, Q8_0 (639 MB) là lựa chọn an toàn.

## 5 · Điều chúng tôi chưa chắc
- Chỉ một lần train với một seed và một cấu hình cố định (r=16, lr 2e-4); chưa biết kết quả dao động bao nhiêu giữa các seed. Lần train đầu (bị mất do Colab ngắt runtime) cho loss gần như trùng, nhưng không được đánh giá trên dev.
- Dev chỉ có 60 task mỗi contract và k = 3, sampling temperature 0.7: một task chênh 1.7 điểm phần trăm, nên các khác biệt nhỏ (ví dụ 0.95 so với 0.97, hay f16 1.00 so với HF 0.97) nằm trong nhiễu.
- Bước 4 chỉ chạy 30/60 task dev (`--limit 30`) và chạy qua llama.cpp, backend khác với transformers ở bước 3.
- Bước 3 chạy với `--batch 4` (mặc định 16) vì OOM trên T4 ở prompt few-shot; batch đổi seed sinh mẫu nhưng base và adapted dùng cùng batch.
- Base chỉ được thử zero và 4-shot, chưa thử many-shot (`--many`); một prompt base mạnh hơn có thể thu hẹp khoảng cách.
- Giải thích về mức tăng SQL (do format) dựa trên đếm lý do hỏng trong `results/*-sql-few.json`, chưa kiểm tra bằng thí nghiệm riêng.
