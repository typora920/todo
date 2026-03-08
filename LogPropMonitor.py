import re
from typing import List
from datetime import datetime
import subprocess
import sys
import argparse


def generate_signal_cmd_and_save(logcat_path: str, target_path: str):
    with open(logcat_path, "r") as logcat_file:
        contents = logcat_file.readlines()
    cmdList = generate_signal_cmd(contents)
    with open(target_path, "w") as target_file:
        target_file.write('\n'.join(cmdList))


def generate_signal_cmd(contents: List[str], use_log_time: bool = True) -> List[str]:
    # 03-07 19:26:46.176510  1551  1809 I MiCarPropertyService: onPropertyChange: prop=Driving#POWER_MODE(0x61407207), area=0x0, stat=0, time=633267664184, val=2
    timestamp_regex = re.compile(r'\d\d-\d\d \d\d:\d\d:\d\d.\d+')
    result = []
    tmp = []
    for item in contents:
        if "MiCarPropertyService:" in item and "onPropertyChange" in item:
            tmp.append(item)
    prev = 0
    for item in tmp:
        match = timestamp_regex.search(item)
        time_str = match.group(0)
        if use_log_time:
            time = datetime.strptime(time_str, "%m-%d %H:%M:%S.%f").timestamp() * 1_000_000_000
        else:
            time = int(item.split("time=")[1].split(", val=")[0])
        if prev == 0:
            prev = time
        if time - prev > 1000000:
            delay = (time - prev) / 1e9
            result.append(f"sleep {delay:.2f}")
        prev = time
        propId = re.findall(r"\((.+?)\)", item)[0]
        area = re.findall(r"area=(.+?),", item)[0]
        val = re.findall(r"val=(.+)", item)[0]
        val = val.replace(" ", "").replace("[", "").replace("]", "")
        cmd = f"adb shell dumpsys car_service inject-vhal-event {propId} {area} {val}"
        result.append(cmd)

    return result


def main(logcat_path, output_path, execute: bool = True):
    print("output_path : " + str(output_path))
    # 读取 logcat 文件内容
    with open(logcat_path, 'r') as f:
        contents = f.readlines()

    # 生成命令列表
    cmd_list = generate_signal_cmd(contents)

    # 将命令列表输出到文件或执行
    if output_path is None:
        # 如果没有输出文件，则直接执行
        execute = True
    else:
        # 如果有输出文件，则将命令列表输出到文件
        with open(output_path, 'w') as f:
            f.write('\n'.join(cmd_list))

        # if not execute:
        #     # 提示用户是否需要执行命令
        #     print(f'命令已经保存到文件 {output_path}，是否需要执行？(y/n)')
        #     answer = input().lower()
        #     if answer in ['y', 'yes']:
        #         execute = True

    # 如果需要执行命令，则执行
    if execute:
        for cmd in cmd_list:
            subprocess.run(cmd, shell=True)


if __name__ == '__main__':
    print(str(sys.argv))
    parser = argparse.ArgumentParser(description="Generate adb shell command from logcat.")
    parser.add_argument("logcat_file", help="Path to the input logcat file.")
    parser.add_argument("--output", default=None, help="Path to the output command file.")
    parser.add_argument("--save_only", action="store_true", default=None, help="Path to the output command file.")
    parser.add_argument("--exec", action="store_true", help="Execute the generated command with adb shell.")

    args = parser.parse_args()
    if args.save_only:
        args.output = "cmd_list.sh"
    main(args.logcat_file, args.output, args.exec)
    #
    #
    # generate_signal_cmd_and_save(args.logcat_file, args.output_file)
    # if args.exec:
    #     cmd = 'cmd.exe /c' if os.name == 'nt' else 'sh -c'
    #     subprocess.run(f'{cmd} "{args.output_file}"')
