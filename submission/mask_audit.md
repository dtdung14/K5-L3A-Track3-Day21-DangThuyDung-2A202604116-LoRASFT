# Mask audit · A-0002 · decision 3/4

Người dùng: Lo lx-0260 bi tre, doi sang xe khac phu hop giup toi.

## Phần được tính loss (37 / 1194 token)

```text
<tool_call>
{"name": "assign_vehicle", "arguments": {"shipment_id": "LX-0260", "vehicle_id": "XL-89"}}
</tool_call><|im_end|>
```

## Phần bị loại khỏi loss (trích)

```text
"customer_id": "C-002", "origin_hub": "CT1", "dest_city": "Cần Thơ", "status": "in_transit", "cold_chain": 0, "weight_kg": 1800, "promised_date": "2027-03-13", "vehicle_id": "XL-90"}
</tool_response><|im_end|>
<|im_start|>assistant
<tool_call>
{"name": "find_vehicles", "arguments": {"hub": "CT1", "vehicle_type": "truck", "min_capacity_kg": 1800}}
</tool_call><|im_end|>
<|im_start|>user
<tool_response>
[{"vehicle_id": "XL-89", "type": "truck", "capacity_kg": 3000}, {"vehicle_id": "XL-87", "type": "truck", "capacity_kg": 5000}]
</tool_response><|im_end|>
<|im_start|>assistant
<think>

</think>


```

| Kiểm tra | Kết quả |
|---|---|
| Tool result có bị tính loss không | False |
| Prompt lúc inference là prefix của text training | True |
| Số token supervised theo mode | {'decision': 37, 'all-assistant': 106, 'everything': 1194} |
| Render cả trajectory: số lượt có prefix đúng | 1/4 |

## Nhận xét của bạn

Ở mode `decision`, loss chỉ rơi vào 37 / 1194 token (3.1%): đúng khối `<tool_call>…assign_vehicle…</tool_call><|im_end|>` mà model phải quyết định ở bước này. System prompt (luật + schema), câu của user, các tool call trước đó và mọi `<tool_response>` đều là context: model đọc chúng nhưng không bị phạt khi đoán sai chúng.
Tool result bị loại khỏi loss vì đó là dữ liệu do database LogiX trả về, không phải lời của model; nếu train lên nó, model học cách tự bịa ra kết quả tool (ví dụ bịa danh sách xe) thay vì gọi tool và chờ observation thật.
Với mode `everything`, 1194 / 1194 token mang loss, nên gần 97% gradient dồn vào việc chép lại system prompt và tool result vốn lặp lại giữa các dòng, làm loãng tín hiệu của đúng phần cần học là quyết định gọi tool nào với tham số nào.
Con số 1/4 ở dòng "whole-trajectory render" cho thấy nếu render cả trajectory một lần thì chỉ 1/4 lượt có prompt inference là prefix của text train (template Qwen3 xử lý khối `<think>` của các lượt cũ khác lượt cuối), nên pipeline tách mỗi quyết định thành một dòng riêng để train và inference nhìn thấy cùng một chuỗi.
