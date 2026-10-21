| Lần | Init Duration (ms) | Duration (ms) | Billed Duration (ms) | Max Memory Used (MB) |
|---|---|---|---|---|
| 1 (cold) |1502.27 ms |557.30 ms |1503 m |111 MB|
| 2 (warm) |1545.09 ms | |1546 ms |111 MB|
| 3 (warm) |1626.64 ms | |1627 ms |111 MB|


| Memory | Duration (warm) | Chi phí tương đối (Duration × Memory) |
|---|---|---|
| 256 MB |1756.75 ms |449.728 |
| 512 MB |1545.53 ms |791.311 |
| 1024 MB |1650.13 ms |1689.733,12 |

# Log
2026-10-20T12:45:16.492000+00:00 2026/10/20/[$LATEST]3821b04ae8a64d9aa36e5e5562c3d56a INIT_START Runtime Version: python:3.12.mainlinev2.v43	Runtime Version ARN: arn:aws:lambda:us-east-1::runtime:0fec05b8b43b0ecfbabe4fd585b35e423f655861556712f8a10b0e8739c36c07
2026-10-20T12:45:17.053000+00:00 2026/10/20/[$LATEST]3821b04ae8a64d9aa36e5e5562c3d56a START RequestId: 61cea565-e62b-42a3-b3ab-ae72b914118d Version: $LATEST
2026-10-20T12:45:19.486000+00:00 2026/10/20/[$LATEST]3821b04ae8a64d9aa36e5e5562c3d56a [INFO]	2026-10-20T12:45:19.486Z	61cea565-e62b-42a3-b3ab-ae72b914118d	{"event": "parse_jd_done", "request_id": "61cea565-e62b-42a3-b3ab-ae72b914118d", "correlation_id": null, "chars": 134, "input_tokens": 1903, "output_tokens": 216, "unverified_evidence": 0}
2026-10-20T12:45:19.501000+00:00 2026/10/20/[$LATEST]3821b04ae8a64d9aa36e5e5562c3d56a END RequestId: 61cea565-e62b-42a3-b3ab-ae72b914118d
2026-10-20T12:45:19.502000+00:00 2026/10/20/[$LATEST]3821b04ae8a64d9aa36e5e5562c3d56a REPORT RequestId: 61cea565-e62b-42a3-b3ab-ae72b914118d	Duration: 2447.82 ms	Billed Duration: 3006 ms	Memory Size: 256 MB	Max Memory Used: 109 MB	Init Duration: 557.30 ms
2026-10-20T12:46:20.207000+00:00 2026/10/20/[$LATEST]7487816b69b243589dc503119df87253 INIT_START Runtime Version: python:3.12.mainlinev2.v43	Runtime Version ARN: arn:aws:lambda:us-east-1::runtime:0fec05b8b43b0ecfbabe4fd585b35e423f655861556712f8a10b0e8739c36c07
2026-10-20T12:46:20.927000+00:00 2026/10/20/[$LATEST]7487816b69b243589dc503119df87253 START RequestId: 6e681717-d7ae-4f12-8860-e483c563b470 Version: $LATEST
2026-10-20T12:46:22.607000+00:00 2026/10/20/[$LATEST]7487816b69b243589dc503119df87253 [INFO]	2026-10-20T12:46:22.607Z	6e681717-d7ae-4f12-8860-e483c563b470	{"event": "parse_jd_done", "request_id": "6e681717-d7ae-4f12-8860-e483c563b470", "correlation_id": null, "chars": 134, "input_tokens": 1903, "output_tokens": 216, "unverified_evidence": 0}
2026-10-20T12:46:22.610000+00:00 2026/10/20/[$LATEST]7487816b69b243589dc503119df87253 END RequestId: 6e681717-d7ae-4f12-8860-e483c563b470
2026-10-20T12:46:22.610000+00:00 2026/10/20/[$LATEST]7487816b69b243589dc503119df87253 REPORT RequestId: 6e681717-d7ae-4f12-8860-e483c563b470	Duration: 1681.63 ms	Billed Duration: 2397 ms	Memory Size: 1024 MB	Max Memory Used: 108 MB	Init Duration: 714.71 ms
2026-10-20T12:53:17.432000+00:00 2026/10/20/[$LATEST]ab740053a31447a6829ae2469d6a849d INIT_START Runtime Version: python:3.12.mainlinev2.v43	Runtime Version ARN: arn:aws:lambda:us-east-1::runtime:0fec05b8b43b0ecfbabe4fd585b35e423f655861556712f8a10b0e8739c36c07
2026-10-20T12:53:18.166000+00:00 2026/10/20/[$LATEST]ab740053a31447a6829ae2469d6a849d START RequestId: db777f82-4990-4645-ad2b-66cfbd0c01c0 Version: $LATEST
2026-10-20T12:53:19.814000+00:00 2026/10/20/[$LATEST]ab740053a31447a6829ae2469d6a849d [INFO]	2026-10-20T12:53:19.814Z	db777f82-4990-4645-ad2b-66cfbd0c01c0	{"event": "parse_jd_done", "request_id": "db777f82-4990-4645-ad2b-66cfbd0c01c0", "correlation_id": null, "chars": 134, "input_tokens": 1903, "output_tokens": 216, "unverified_evidence": 0}
2026-10-20T12:53:19.817000+00:00 2026/10/20/[$LATEST]ab740053a31447a6829ae2469d6a849d END RequestId: db777f82-4990-4645-ad2b-66cfbd0c01c0
2026-10-20T12:53:19.817000+00:00 2026/10/20/[$LATEST]ab740053a31447a6829ae2469d6a849d REPORT RequestId: db777f82-4990-4645-ad2b-66cfbd0c01c0	Duration: 1650.13 ms	Billed Duration: 2380 ms	Memory Size: 1024 MB	Max Memory Used: 108 MB	Init Duration: 729.58 ms
2026-10-20T12:54:06.355000+00:00 2026/10/20/[$LATEST]4726cd245309414881cff5748927264b INIT_START Runtime Version: python:3.12.mainlinev2.v43	Runtime Version ARN: arn:aws:lambda:us-east-1::runtime:0fec05b8b43b0ecfbabe4fd585b35e423f655861556712f8a10b0e8739c36c07
2026-10-20T12:54:07.070000+00:00 2026/10/20/[$LATEST]4726cd245309414881cff5748927264b START RequestId: 1c578b2d-222d-4116-995e-a743d582b42d Version: $LATEST
2026-10-20T12:54:09.084000+00:00 2026/10/20/[$LATEST]4726cd245309414881cff5748927264b [INFO]	2026-10-20T12:54:09.084Z	1c578b2d-222d-4116-995e-a743d582b42d	{"event": "parse_jd_done", "request_id": "1c578b2d-222d-4116-995e-a743d582b42d", "correlation_id": null, "chars": 134, "input_tokens": 1903, "output_tokens": 216, "unverified_evidence": 0}
2026-10-20T12:54:09.088000+00:00 2026/10/20/[$LATEST]4726cd245309414881cff5748927264b END RequestId: 1c578b2d-222d-4116-995e-a743d582b42d
2026-10-20T12:54:09.088000+00:00 2026/10/20/[$LATEST]4726cd245309414881cff5748927264b REPORT RequestId: 1c578b2d-222d-4116-995e-a743d582b42d	Duration: 2016.56 ms	Billed Duration: 2728 ms	Memory Size: 512 MB	Max Memory Used: 108 MB	Init Duration: 710.70 ms
2026-10-20T12:54:22.094000+00:00 2026/10/20/[$LATEST]4726cd245309414881cff5748927264b START RequestId: e832cc24-38c3-4766-8bf1-2d35f0117292 Version: $LATEST
2026-10-20T12:54:23.638000+00:00 2026/10/20/[$LATEST]4726cd245309414881cff5748927264b [INFO]	2026-10-20T12:54:23.637Z	e832cc24-38c3-4766-8bf1-2d35f0117292	{"event": "parse_jd_done", "request_id": "e832cc24-38c3-4766-8bf1-2d35f0117292", "correlation_id": null, "chars": 134, "input_tokens": 1903, "output_tokens": 216, "unverified_evidence": 0}
2026-10-20T12:54:23.640000+00:00 2026/10/20/[$LATEST]4726cd245309414881cff5748927264b END RequestId: e832cc24-38c3-4766-8bf1-2d35f0117292
2026-10-20T12:54:23.640000+00:00 2026/10/20/[$LATEST]4726cd245309414881cff5748927264b REPORT RequestId: e832cc24-38c3-4766-8bf1-2d35f0117292	Duration: 1545.53 ms	Billed Duration: 1546 ms	Memory Size: 512 MB	Max Memory Used: 109 MB
2026-10-20T12:55:04.312000+00:00 2026/10/20/[$LATEST]f324c66d40dc4de8aa6d8b9e05fa49c7 INIT_START Runtime Version: python:3.12.mainlinev2.v43	Runtime Version ARN: arn:aws:lambda:us-east-1::runtime:0fec05b8b43b0ecfbabe4fd585b35e423f655861556712f8a10b0e8739c36c07
2026-10-20T12:55:05.025000+00:00 2026/10/20/[$LATEST]f324c66d40dc4de8aa6d8b9e05fa49c7 START RequestId: f59606a4-2c9f-4ccd-b5b3-0f379362db5b Version: $LATEST
2026-10-20T12:55:07.546000+00:00 2026/10/20/[$LATEST]f324c66d40dc4de8aa6d8b9e05fa49c7 [INFO]	2026-10-20T12:55:07.546Z	f59606a4-2c9f-4ccd-b5b3-0f379362db5b	{"event": "parse_jd_done", "request_id": "f59606a4-2c9f-4ccd-b5b3-0f379362db5b", "correlation_id": null, "chars": 134, "input_tokens": 1903, "output_tokens": 216, "unverified_evidence": 0}
2026-10-20T12:55:07.553000+00:00 2026/10/20/[$LATEST]f324c66d40dc4de8aa6d8b9e05fa49c7 END RequestId: f59606a4-2c9f-4ccd-b5b3-0f379362db5b
2026-10-20T12:55:07.553000+00:00 2026/10/20/[$LATEST]f324c66d40dc4de8aa6d8b9e05fa49c7 REPORT RequestId: f59606a4-2c9f-4ccd-b5b3-0f379362db5b	Duration: 2526.98 ms	Billed Duration: 3236 ms	Memory Size: 256 MB	Max Memory Used: 108 MB	Init Duration: 708.22 ms
2026-10-20T12:55:12.295000+00:00 2026/10/20/[$LATEST]f324c66d40dc4de8aa6d8b9e05fa49c7 START RequestId: ebc9c0f4-31dd-44e0-acdf-b061c23eb5a5 Version: $LATEST
2026-10-20T12:55:14.034000+00:00 2026/10/20/[$LATEST]f324c66d40dc4de8aa6d8b9e05fa49c7 [INFO]	2026-10-20T12:55:14.033Z	ebc9c0f4-31dd-44e0-acdf-b061c23eb5a5	{"event": "parse_jd_done", "request_id": "ebc9c0f4-31dd-44e0-acdf-b061c23eb5a5", "correlation_id": null, "chars": 134, "input_tokens": 1903, "output_tokens": 216, "unverified_evidence": 0}
2026-10-20T12:55:14.053000+00:00 2026/10/20/[$LATEST]f324c66d40dc4de8aa6d8b9e05fa49c7 END RequestId: ebc9c0f4-31dd-44e0-acdf-b061c23eb5a5
2026-10-20T12:55:14.053000+00:00 2026/10/20/[$LATEST]f324c66d40dc4de8aa6d8b9e05fa49c7 REPORT RequestId: ebc9c0f4-31dd-44e0-acdf-b061c23eb5a5	Duration: 1756.75 ms	Billed Duration: 1757 ms	Memory Size: 256 MB	Max Memory Used: 109 MB