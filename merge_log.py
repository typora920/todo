import os
import argparse
import zipfile
import gzip
import tarfile
import shutil
from datetime import datetime

def extract_zip(zip_path, extract_to):
    with zipfile.ZipFile(zip_path, 'r') as zip_ref:
        zip_ref.extractall(extract_to)

def extract_gzip(gzip_path, extract_to):
    with gzip.open(gzip_path, 'rb') as gz_ref:
        with open(extract_to, 'wb') as out_file:
            shutil.copyfileobj(gz_ref, out_file)

def extract_tar(tar_path, extract_to):
    with tarfile.open(tar_path, 'r:*') as tar_ref:  # 'r:*' 自动检测压缩格式
        tar_ref.extractall(extract_to)

def process_directory(input_dir, output_dir, file_name, merged_files):
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)
    
    for root, dirs, files in os.walk(input_dir):
        for file in files:
            file_path = os.path.join(root, file)
            if file.endswith('.zip'):
                extract_dir = os.path.join(input_dir, file[:-4])
                print('handle zip, extract dir:' + extract_dir + ', file:' + file + ',dir:' + str(dirs))
                extract_zip(file_path, extract_dir)
                process_directory(extract_dir, output_dir, file_name, merged_files)
            elif file.endswith('.gz') and not file.endswith('.tar.gz'):
                extract_dir = os.path.join(input_dir, file[:-3])
                print('handle gz, extract dir:' + extract_dir)
                extract_gzip(file_path, extract_dir)
                process_directory(extract_dir, output_dir, file_name, merged_files)
            elif file.endswith('.tar.gz') or file.endswith('.tar'):
                extract_dir = os.path.join(input_dir, file[:-7] if file.endswith('.tar.gz') else file[:-4])
                print('handle tar, extract dir:' + extract_dir)
                extract_tar(file_path, extract_dir)
                process_directory(extract_dir, output_dir, file_name, merged_files)
            else:
                output_file_path = os.path.join(output_dir, file_name)
                try:
                    if (file_path not in merged_files) and output_file_path != file_path:
                        merged_files.add(file_path)
                        print('merge file:' + file_path)
                        with open(file_path, 'r', encoding='utf-8') as infile, \
                             open(output_file_path, 'a', encoding='utf-8') as outfile:
                            outfile.write(infile.read())
                except UnicodeDecodeError:
                    print(f"Skipping file {file_path} due to encoding issues.")

def main():
    parser = argparse.ArgumentParser(description="Process zip, gzip, and tar files to extract text files.")
    parser.add_argument('--dir', required=True, help="Directory containing compressed files")
    parser.add_argument('--output', required=True, help="Directory to output extracted text files")
    args = parser.parse_args()
    output_file_name = datetime.now().strftime('%Y_%m_%d_%H_%M_%S') + '.txt'
    process_directory(args.dir, args.output, output_file_name, set())
    os.startfile(os.path.join(args.output, output_file_name))

if __name__ == "__main__":
    main()