# RiverCRI — Hệ thống WebGIS Đánh giá Rủi ro Thủy lực & An toàn Công trình Hạ du

Sản phẩm công nghệ lõi thuộc **Đề tài KHCN cấp Quốc gia KC08.15/21-30** (Chuyên đề Nội dung 3.4).
- **Cơ quan chủ trì:** Phòng Thí nghiệm Trọng điểm Quốc gia về Động lực học Sông Biển (KLORCE)
- **Chủ nhiệm đề tài:** TS. Hoàng Đức Vinh

## 1. Cấu trúc thư mục
```text
rivercri_webapp/
├── app.py                                      # Giao diện chính WebApp (Streamlit)
├── hydraulics_engine.py                        # Lõi tính toán thủy lực - địa kỹ thuật & CRI
├── data/
│   └── RiverCRI_Database_QN_BD_Full.xlsx       # Cơ sở dữ liệu 459 công trình (Quảng Ngãi & Bình Định)
├── assets/
│   └── images/                                 # Thư mục chứa ảnh khảo sát thực địa (VD: bay_yen_2026.jpg)
├── requirements.txt
└── README.md
```

## 2. Hướng dẫn chạy thử trên máy tính (Anaconda / Python)
Mở **Anaconda Prompt** (hoặc Terminal), di chuyển vào thư mục `rivercri_webapp` và chạy lần lượt 2 lệnh:

```bash
pip install -r requirements.txt
streamlit run app.py
```
Trình duyệt sẽ tự động mở ứng dụng tại địa chỉ `http://localhost:8501`.
