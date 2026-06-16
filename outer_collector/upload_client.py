import requests
import os
import argparse
import sys

def upload_to_m_domain(zip_file_path: str, target_url: str):
    """
    将生成的 ZIP 文件通过 POST 请求上传到 M 域的接口。
    """
    if not os.path.exists(zip_file_path):
        print(f"Error: ZIP file not found at {zip_file_path}")
        sys.exit(1)

    print(f"Uploading {zip_file_path} to {target_url}...")
    
    try:
        with open(zip_file_path, 'rb') as f:
            files = {'file': (os.path.basename(zip_file_path), f, 'application/zip')}
            response = requests.post(target_url, files=files, timeout=30)
            
        if response.status_code == 200:
            print("Upload successful!")
            print(f"Response: {response.json()}")
        else:
            print(f"Upload failed with status code {response.status_code}")
            print(f"Error detail: {response.text}")
            sys.exit(1)
            
    except requests.exceptions.RequestException as e:
        print(f"Failed to connect to M Domain server: {e}")
        sys.exit(1)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="上传 ZIP 包到 M 域服务器")
    parser.add_argument("zip_path", type=str, help="要上传的 ZIP 文件路径")
    parser.add_argument("--url", type=str, default=os.environ.get("M_DOMAIN_API_URL", "http://localhost:8001/api/upload_zip"), 
                        help="M 域接收文件的 API 地址 (默认为环境变量 M_DOMAIN_API_URL 或 http://localhost:8001/api/upload_zip)")
    
    args = parser.parse_args()
    upload_to_m_domain(args.zip_path, args.url)