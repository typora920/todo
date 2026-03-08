import os
import sys
import subprocess
import argparse
import sqlite3
import tempfile
import logging
import psutil

logging.basicConfig(
    level=logging.INFO,
    format="{asctime}[{levelname}] {message}",
    handlers=[
        logging.StreamHandler(sys.stdout),
    ],
    style="{",
)
logger = logging.getLogger("logger")


# SQLite数据库文件路径
DATABASE_PATH = os.path.join(tempfile.gettempdir(), "apk_output_dir.db")


def init_db():
    # 初始化数据库，创建表
    conn = sqlite3.connect(DATABASE_PATH)
    cursor = conn.cursor()
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS apk_output (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            output_dir TEXT NOT NULL
        )
    """
    )
    conn.commit()
    conn.close()


def clear_db():
    # 清空数据库中的数据
    conn = sqlite3.connect(DATABASE_PATH)
    cursor = conn.cursor()
    cursor.execute("DELETE FROM apk_output")
    conn.commit()
    conn.close()


def save_output_dir(output_dir):
    # 将输出目录保存到数据库
    conn = sqlite3.connect(DATABASE_PATH)
    cursor = conn.cursor()
    cursor.execute("INSERT INTO apk_output (output_dir) VALUES (?)", (output_dir,))
    conn.commit()
    conn.close()


def get_output_apks():
    # 从数据库中获取输出目录
    conn = sqlite3.connect(DATABASE_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT output_dir FROM apk_output")
    result = [item[0] for item in cursor.fetchall()]
    conn.close()
    return result


def pull_apk(package_names, output_dir, device_id):
    # 清空数据库中之前存放的数据
    clear_db()
    # 将逗号分隔的包名拆分为列表
    packages = package_names.split(",")
    for package_name in packages:
        # 获取APK路径
        adb_command = (
            f"adb -s {device_id} shell pm path {package_name}"
            if device_id
            else f"adb shell pm path {package_name}"
        )
        result = subprocess.run(adb_command, shell=True, capture_output=True, text=True)
        if result.returncode != 0:
            print(f"Error: {result.stderr}")
            continue

        apk_path = result.stdout.strip().split(":")[1]

        # 拉取APK到指定目录
        output_apk_path = os.path.join(output_dir, f"{package_name}.apk")
        adb_pull_command = (
            f"adb -s {device_id} pull {apk_path} {output_apk_path}"
            if device_id
            else f"adb pull {apk_path} {output_apk_path}"
        )
        result = subprocess.run(
            adb_pull_command, shell=True, capture_output=True, text=True
        )
        if result.returncode == 0:
            print(f"APK {package_name} pulled successfully to {output_apk_path}")
            # 将输出目录的绝对路径保存到数据库
            save_output_dir(output_apk_path)
        else:
            print(f"Error: {result.stderr}")


def install_apk(args):
    # 从数据库中获取输出目录
    apks = get_output_apks()
    logger.info(apks)
    if not apks:
        print(
            "Error: Output directory not found in database. Please pull the APK first."
        )
        return
    logger.info(f'apks: {",".join(apks)}')
    # 安装指定目录下的所有APK
    for apk_file in apks:
        if apk_file.endswith(".apk"):
            adb_install_command = (
                f"adb -s {args.device} install -r -d -t {apk_file}"
                if args.device
                else f"adb install -r {apk_file}"
            )
            result = subprocess.run(
                adb_install_command, shell=True, capture_output=True, text=True
            )
            if result.returncode == 0:
                print(f"APK {apk_file} installed successfully.")
            else:
                print(f"Error installing {apk_file}: {result.stderr}")


def kill(pid):
    pp = psutil.Process(pid)
    for cp in pp.children(recursive=True):
        cp.kill()
    pp.kill()


def main():
    # 初始化数据库
    init_db()
    parser = argparse.ArgumentParser(
        description="Pull and install APK from/to Android device."
    )
    parser.add_argument(
        "--package",
        type=str,
        help="Package names of the APKs to pull, separated by commas."
    )
    parser.add_argument("--output", type=str, help="Output directory to save the APKs.")
    parser.add_argument(
        "--device", type=str, help="Device ID to specify which device to use."
    )
    parser.add_argument(
        "--reinstall",
        action="store_true",
        help="Reinstall APKs from the output directory.",
    )
    args = parser.parse_args()
    if args.reinstall:
        install_apk(args)
    else:
        output = args.output
        if not output:
            output = os.getcwd()
        if os.path.isfile(output):
            logger.error(f"错误:输出路径:[{output}]要求是一个目录")
            kill(os.getpid())
        if not os.path.exists(output):
            try:
                os.mkdir(output)
            except FileExistsError:
                pass
            except OSError as e:
                logger.error(f"错误:创建目录[{output}]失败；失败原因:{str(e)}")
                kill(os.getpid())
        pull_apk(args.package, args.output, args.device)


if __name__ == "__main__":
    try:
        logger.info('任务开始执行...')
        main()
    except KeyboardInterrupt as e:
        logger.error("用户打断了执行流程...")
        kill(os.getpid())
    except Exception as e:
        logger.error("任务执行失败:{}".format(str(e)))
        kill(os.getpid())
    else:
        logger.info("任务执行成功...")
        kill(os.getpid())
