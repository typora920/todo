#!/usr/bin/env python3
"""
日志抓取脚本 - 用于Android设备日志收集

功能:
1. 设置VoiceMain日志标签为DEBUG级别
2. 清除现有日志缓存
3. 抓取日志并保存到指定路径

用法:
    python grab_log.py <输出路径>

示例:
    python grab_log.py ./logs
    python grab_log.py /tmp/android_logs
"""

import sys
import subprocess
import datetime
import argparse
from pathlib import Path


def run_adb_command(command: str, check: bool = True) -> subprocess.CompletedProcess:
    """
    执行ADB命令
    
    Args:
        command: 要执行的命令
        check: 是否检查命令执行结果
        
    Returns:
        subprocess.CompletedProcess对象
        
    Raises:
        subprocess.CalledProcessError: 当命令执行失败且check=True时
    """
    try:
        print(f"执行命令: {command}")
        result = subprocess.run(
            command,
            shell=True,
            capture_output=True,
            text=True,
            check=check
        )
        
        if result.returncode == 0:
            print("命令执行成功")
            if result.stdout.strip():
                print(f"输出: {result.stdout.strip()}")
        else:
            print(f"命令执行失败 (返回码: {result.returncode})")
            if result.stderr.strip():
                print(f"错误: {result.stderr.strip()}")
                
        return result
        
    except subprocess.CalledProcessError as e:
        print(f"命令执行异常: {e}")
        raise


def check_adb_devices() -> bool:
    """
    检查是否有可用的ADB设备
    
    Returns:
        bool: 是否有可用设备
    """
    try:
        result = subprocess.run(
            "adb devices",
            shell=True,
            capture_output=True,
            text=True,
            check=True
        )
        
        lines = result.stdout.strip().split('\n')[1:]  # 跳过标题行
        devices = [line for line in lines if line.strip() and 'device' in line]
        
        if devices:
            print(f"发现 {len(devices)} 个ADB设备")
            for device in devices:
                print(f"  - {device}")
            return True
        else:
            print("未发现可用的ADB设备")
            return False
            
    except subprocess.CalledProcessError:
        print("无法执行 'adb devices' 命令")
        return False


def grab_logs(output_path: str, file_name: str = None) -> None:
    """
    执行日志抓取流程
    
    Args:
        output_path: 日志输出路径
        file_name: 可选的日志文件名，不指定则使用时间戳格式
    """
    # 检查ADB设备
    if not check_adb_devices():
        raise RuntimeError("请确保设备已连接并启用USB调试")
    
    # 创建输出目录
    output_dir = Path(output_path)
    output_dir.mkdir(parents=True, exist_ok=True)
    print(f"输出目录: {output_dir.absolute()}")
    
    # 生成日志文件名
    if file_name:
        # 使用用户指定的文件名，如果没有扩展名则添加.txt
        if not file_name.endswith('.txt'):
            log_filename = f"{file_name}.txt"
        else:
            log_filename = file_name
    else:
        # 使用默认的时间戳格式
        timestamp = datetime.datetime.now().strftime("%Y_%m_%d_%H-%M-%S")
        log_filename = f"log_{timestamp}.txt"
    log_filepath = output_dir / log_filename
    
    print(f"日志文件: {log_filename}")
    
    try:
        # 1. 在设置日志标签和清除缓存前，先尝试以root权限重启adb
        print("\n1. 以root权限重启adb...")
        run_adb_command("adb root")

        # 2. 设置VoiceMain日志标签为DEBUG
        print("\n2. 设置VoiceMain日志标签...")
        run_adb_command("adb shell setprop persist.log.tag.VoiceMain D")
        
        # 3. 清除日志缓存
        print("\n3. 清除日志缓存...")
        run_adb_command("adb logcat -c")
        
        # 4. 开始抓取日志
        print(f"\n4. 开始抓取日志到: {log_filepath}")
        print("按 Ctrl+C 停止日志抓取...")
        
        # 执行日志抓取命令
        with open(log_filepath, 'w', encoding='utf-8') as log_file:
            process = subprocess.Popen(
                "adb logcat",
                shell=True,
                stdout=log_file,
                stderr=subprocess.PIPE,
                text=True
            )
            
            try:
                # 等待用户中断
                process.wait()
            except KeyboardInterrupt:
                print("\n\n收到中断信号，正在停止日志抓取...")
                process.terminate()
                process.wait()
        print("日志抓取已停止")
                
        print(f"日志已保存到: {log_filepath}")
        
    except Exception as e:
        raise RuntimeError(f"日志抓取过程中发生错误: {e}") from e


def main():
    """主函数"""
    parser = argparse.ArgumentParser(
        description="Android设备日志抓取工具",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例用法:
  %(prog)s ./logs                    # 保存到当前目录下的logs文件夹
  %(prog)s /tmp/android_logs         # 保存到绝对路径
  %(prog)s .                         # 保存到当前目录
  %(prog)s ./logs -f mylog           # 保存为 mylog.txt
  %(prog)s ./logs --file_name test   # 保存为 test.txt
        """
    )
    
    parser.add_argument(
        "output_path",
        help="日志输出路径"
    )
    
    parser.add_argument(
        "-f", "--file_name",
        help="指定日志文件名（不指定则使用时间戳格式: log_YYYY_MM_DD_HH-MM-SS.txt）"
    )
    
    parser.add_argument(
        "-v", "--version",
        action="version",
        version="%(prog)s 1.0.0"
    )
    
    args = parser.parse_args()
    
    # 验证输出路径
    if not args.output_path:
        print("请指定输出路径")
        parser.print_help()
        raise ValueError("缺少输出路径参数")
    
    print("=" * 60)
    print("Android日志抓取工具")
    print("=" * 60)
    
    # 执行日志抓取
    grab_logs(args.output_path, args.file_name)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"{exc}", file=sys.stderr)
        sys.exit(1)
    else:
        sys.exit(0)
