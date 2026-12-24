import requests
import os
import re
import requests
from urllib.parse import urlparse
import threading
import threading
import requests
import os
import time
from queue import Queue
import math


def get_filename_from_response(response, url):
    # تلاش برای گرفتن نام فایل از هدر Content-Disposition
    cd = response.headers.get("content-disposition")
    if cd:
        fname_match = re.findall('filename="?(.+)"?', cd)
        if fname_match:
            return fname_match[0]
    # fallback: گرفتن نام فایل از url
    return os.path.basename(url.split("?")[0])


def download(url, save_dir="downloads"):
    try:
        response = requests.get(url, verify=False ,timeout=30)
        response.raise_for_status()  # خطا برای وضعیت‌های 4xx/5xx

        # ایجاد دایرکتوری مقصد
        os.makedirs(save_dir, exist_ok=True)

        # استخراج نام فایل
        filename = get_filename_from_response(response, url)
        save_path = os.path.join(save_dir, filename)

        # بررسی وجود فایل
        if os.path.exists(save_path):
            print(f"⚠️ فایل موجود است: {save_path}")
            return save_path  # برگرداندن مسیر فایل موجود

        # دانلود و ذخیره فایل
        with open(save_path, "wb") as f:
            for chunk in response.iter_content(chunk_size=8192):
                if chunk:  # فیلتر chunk‌های خالی
                    f.write(chunk)

        print(f"✅ دانلود موفق: {save_path}")
        return save_path  # برگرداندن مسیر فایل دانلود شده

    except requests.exceptions.RequestException as e:
        print(f"❌ خطای شبکه/سرور: {e}")
    except OSError as e:
        print(f"❌ خطای سیستم فایل: {e}")

    return None



class UniversalDownloadManager:
    def __init__(self, chunks_per_file=10, max_threads=50):
        self.chunks_per_file = chunks_per_file
        self.max_threads = max_threads
        self.semaphore = threading.Semaphore(max_threads)
        self.progress_queue = Queue()
        self.error_queue = Queue()
    
    def get_file_size(self, url):
        try:
            response = requests.head(url, timeout=10, allow_redirects=True,verify=False)
            if response.status_code == 200:
                return int(response.headers.get('content-length', 0))
            return 0
        except Exception as e:
            print(f"خطا در دریافت سایز {url}: {e}")
            return 0
    
    def download_chunk(self, url, output_file, start_byte, end_byte, chunk_id, file_index):
        try:
            with self.semaphore:
                headers = {'Range': f'bytes={start_byte}-{end_byte}'}
                response = requests.get(url, headers=headers, stream=True, timeout=60,verify=False)
                response.raise_for_status()
                
                temp_filename = f"{output_file}.chunk{chunk_id:03d}"
                os.makedirs(os.path.dirname(output_file) if os.path.dirname(output_file) else '.', exist_ok=True)
                
                with open(temp_filename, 'wb') as f:
                    for chunk in response.iter_content(chunk_size=8192):
                        if chunk:
                            f.write(chunk)
                
                self.progress_queue.put({
                    'type': 'chunk_complete',
                    'file_index': file_index,
                    'chunk_id': chunk_id
                })
                
                return True, None
        except Exception as e:
            return False, str(e)
    
    def download_single_file(self, url, output_file, file_index):
        try:
            total_size = self.get_file_size(url)
            if total_size == 0:
                return False, f"نمی‌توان سایز فایل {file_index} را دریافت کرد", None
            
            chunk_size = math.ceil(total_size / self.chunks_per_file)
            chunk_threads = []
            chunk_results = []
            
            for i in range(self.chunks_per_file):
                start = i * chunk_size
                end = min(start + chunk_size - 1, total_size - 1)
                
                thread = threading.Thread(
                    target=lambda s=start, e=end, idx=i: chunk_results.append(
                        self.download_chunk(url, output_file, s, e, idx, file_index)
                    )
                )
                chunk_threads.append(thread)
                thread.start()
            
            for thread in chunk_threads:
                thread.join()
            
            errors = [err for success, err in chunk_results if not success]
            if errors:
                return False, f"خطا در فایل {file_index}: {errors[0]}", None
            
            if not self._combine_chunks(output_file, self.chunks_per_file):
                return False, f"خطا در ترکیب chunkهای فایل {file_index}", None
            
            self._cleanup_chunks(output_file, self.chunks_per_file)
            
            if os.path.exists(output_file):
                file_size = os.path.getsize(output_file)
                size_mb = file_size / (1024 * 1024)
                size_gb = file_size / (1024 * 1024 * 1024)
                
                self.progress_queue.put({
                    'type': 'file_complete',
                    'file_index': file_index,
                    'size': file_size,
                    'file_path': output_file
                })
                
                return True, f"فایل {file_index} کامل شد - {size_mb:.2f} MB ({size_gb:.2f} GB)", output_file
            else:
                return False, f"فایل {file_index} ایجاد نشد", None
                
        except Exception as e:
            return False, f"خطا در فایل {file_index}: {str(e)}", None
    
    def _combine_chunks(self, output_file, num_chunks):
        try:
            with open(output_file, 'wb') as outfile:
                for i in range(num_chunks):
                    chunk_file = f"{output_file}.chunk{i:03d}"
                    if os.path.exists(chunk_file):
                        with open(chunk_file, 'rb') as infile:
                            outfile.write(infile.read())
                    else:
                        return False
            return True
        except Exception as e:
            print(f"خطا در ترکیب: {e}")
            return False
    
    def _cleanup_chunks(self, output_file, num_chunks):
        for i in range(num_chunks):
            chunk_file = f"{output_file}.chunk{i:03d}"
            if os.path.exists(chunk_file):
                try:
                    os.remove(chunk_file)
                except:
                    pass
    
    def download_files(self, url_list, output_dir="downloads", custom_filenames=None):
        os.makedirs(output_dir, exist_ok=True)
        
        if custom_filenames and len(custom_filenames) == len(url_list):
            output_files = [os.path.join(output_dir, name) for name in custom_filenames]
        else:
            output_files = []
            for i, url in enumerate(url_list):
                filename = os.path.basename(url) or f"file_{i+1:03d}.bin"
                output_files.append(os.path.join(output_dir, filename))
        
        threads = []
        results = []
        
        print(f"🚀 شروع دانلود {len(url_list)} فایل...")
        print(f"📁 مسیر ذخیره‌سازی: {os.path.abspath(output_dir)}")
        
        for i, (url, output_file) in enumerate(zip(url_list, output_files)):
            thread = threading.Thread(
                target=lambda u=url, f=output_file, idx=i+1, r=results: r.append(
                    (idx, self.download_single_file(u, f, idx))
                )
            )
            threads.append(thread)
            thread.start()
            print(f"📄 فایل {i+1} → {os.path.basename(output_file)}")
        
        self.monitor_progress(len(url_list))
        
        for thread in threads:
            thread.join()
        
        self.progress_queue.put({'type': 'all_complete'})
        
        return results, output_files
    
    def monitor_progress(self, total_files):
        completed_files = 0
        completed_chunks = 0
        total_chunks = total_files * self.chunks_per_file
        
        print("\n📊 پیشرفت دانلود:")
        
        while completed_files < total_files:
            try:
                progress_data = self.progress_queue.get(timeout=60)
                
                if progress_data['type'] == 'chunk_complete':
                    completed_chunks += 1
                    print(f"  ✅ فایل {progress_data['file_index']} - Chunk {progress_data['chunk_id']+1} کامل شد")
                    
                elif progress_data['type'] == 'file_complete':
                    completed_files += 1
                    file_path = progress_data.get('file_path', '')
                    filename = os.path.basename(file_path)
                    size_mb = progress_data['size'] / (1024 * 1024)
                    print(f"🎉 فایل {progress_data['file_index']} کامل شد! ({size_mb:.2f} MB) - {filename}")
                    print(f"📁 مسیر: {file_path}")
                    print(f"📊 وضعیت: {completed_files}/{total_files} فایل - {completed_chunks}/{total_chunks} chunk")
                    
            except:
                if completed_files >= total_files:
                    break
    
    def get_downloaded_file_paths(self, results):
        """دریافت مسیر فایل‌های دانلود شده"""
        successful_paths = []
        
        for file_index, (success, message, file_path) in results:
            if success and file_path and os.path.exists(file_path):
                successful_paths.append({
                    'index': file_index,
                    'filename': os.path.basename(file_path),
                    'directory': os.path.dirname(file_path),
                    'absolute_path': os.path.abspath(file_path),
                    'size_bytes': os.path.getsize(file_path),
                    'size_mb': os.path.getsize(file_path) / (1024 * 1024),
                    'size_gb': os.path.getsize(file_path) / (1024 * 1024 * 1024),
                    'message': message
                })
        
        return successful_paths
    
    def show_download_locations(self, results):
        successful_paths = self.get_downloaded_file_paths(results)
        
        if not successful_paths:
            print("❌ هیچ فایلی دانلود نشد")
            return
        
        print("\n" + "="*70)
        print("📁 مکان فایل‌های دانلود شده")
        print("="*70)
        
        for file_info in successful_paths:
            print(f"\n📄 فایل {file_info['index']}:")
            print(f"   نام: {file_info['filename']}")
            print(f"   مسیر: {file_info['absolute_path']}")
            print(f"   سایز: {file_info['size_mb']:.2f} MB ({file_info['size_gb']:.2f} GB)")
            print(f"   وضعیت: {file_info['message']}")
        
        print(f"\n📊 جمع‌بندی: {len(successful_paths)} فایل در مسیرهای بالا ذخیره شدند")

