# -*- coding=utf-8
import argparse
import os
import sys
import json
from colorama import init, Fore
import shutil
import re
import subprocess
import glob
from threading import Thread
import logging
import psutil

init()


def process_args():
    # 创建解析器
    parser = argparse.ArgumentParser(description='应用打包脚本')
    # 添加参数
    parser.add_argument('--project', help='工程所在目录', required=False)
    # 添加参数
    parser.add_argument('--out_dir', help='apk包的生成目录', required=False)
    # 添加参数
    parser.add_argument('--config', help='配置文件路径', required=True)
    # 添加参数
    parser.add_argument('--clear', action='store_true',
                        help='是否清除之前的生成目录', required=False)
    # 添加参数
    parser.add_argument('--clean', action='store_true',
                        help='在执行打包命令时，是否要添加clean选项', required=False)
    return parser.parse_args()


def find_files_with_suffix(directory, suffix):
    pattern = os.path.join(directory, '**', f'*{suffix}')
    return glob.glob(pattern, recursive=True)


def delete_file_safely(file, keep_self=False):
    if not os.path.exists(file):
        return
    if os.path.isfile(file):
        try:
            os.remove(file)
        except Exception as e:
            print('{}错误:删除文件[{}{}{}]{}{}'.format(
                Fore.RED, Fore.YELLOW, os.path.abspath(file), Fore.RESET, str(e), Fore.RESET))
    else:
        try:
            if not keep_self:
                shutil.rmtree(file)
            else:
                for f in os.listdir(file):
                    if f != '.' and f != '..':
                        if os.path.isdir(f):
                            shutil.rmtree(f)
                        else:
                            os.remove(f)
        except Exception as e:
            print('{}错误:删除目录[{}{}{}]{}'.format(
                Fore.RED, Fore.YELLOW, os.path.abspath(file), Fore.RESET, str(e), Fore.RESET))


def update_gradle_properties(file_path, new_version_code, new_version_name):
    with open(file_path, 'r') as file:
        lines = file.readlines()
    version_code_pattern = re.compile(r'^(versionCode\s*=\s*)\d+')
    version_name_pattern = re.compile(r'^(versionName\s*=\s*).+')
    with open(file_path, 'w') as file:
        for line in lines:
            if version_code_pattern.match(line):
                line = version_code_pattern.sub(
                    r'\g<1>{}'.format(new_version_code), line)
            elif version_name_pattern.match(line):
                line = version_name_pattern.sub(
                    r'\g<1>{}'.format(new_version_name), line)
            file.write(line)


def run_gradle_build(cwd, flavor, out_dir, version_code):

    def setup_logging():
        for handler in logging.root.handlers[:]:
            logging.root.removeHandler(handler)
        logging.basicConfig(
            level=logging.DEBUG,
            format='{asctime}[{levelname}] {message}',
            handlers=[
                logging.FileHandler(os.path.join(
                    out_dir, '{}_{}.log'.format(version_code, flavor))),
                logging.StreamHandler(sys.stdout)
            ],
            style='{')

    def log_subprocess_output(pipe):
        try:
            for line in iter(pipe.readline, ''):
                logging.info(line.strip())
        except Exception as e:
            raise (e)

    setup_logging()
    try:
        cmd = ['./gradlew', 'clean'] if args.clean else ['./gradlew']
        cmd.append('assemble{}{}'.format(flavor[0].upper(), flavor[1:]))
        cmd.append('--stacktrace')
        print(f"exec shell: {Fore.RED}{' '.join(cmd)}{Fore.RESET}")
        with subprocess.Popen([' '.join(cmd)], stdout=subprocess.PIPE, shell=True, stderr=subprocess.PIPE, text=True, cwd=cwd) as process:
            stdout_thread = Thread(
                target=log_subprocess_output, args=(process.stdout,))
            stderr_thread = Thread(
                target=log_subprocess_output, args=(process.stderr,))
            stdout_thread.start()
            stderr_thread.start()
            stdout_thread.join()
            stderr_thread.join()
            return_code = process.wait()
            logging.info(f'Gradle构建任务结束，返回码{return_code}')
            if return_code != 0:
                raise (AssertionError('return_code : {}'.format(return_code)))
    except Exception as e:
        logging.error('打包失败:{}'.format(str(e)))
        raise (e)


def is_windows():
    return 'windows' in sys.platform or 'win32' in sys.platform


def kill(pid):
    pp = psutil.Process(pid)
    for cp in pp.children(recursive=True):
        cp.kill()
    pp.kill()


if __name__ == '__main__':
    try:
        args = process_args()
        out_dir = args.out_dir
        if not out_dir:
            out_dir = os.getcwd()
        if os.path.isfile(out_dir):
            print('{}错误:输出路径:[{}]要求是一个目录{}'.format(
                Fore.RED, out_dir, Fore.RESET))
            sys.exit(1)
        if os.path.exists(out_dir):
            if args.clear:
                delete_file_safely(out_dir, not args.out_dir)
        if not os.path.exists(out_dir):
            try:
                os.mkdir(out_dir)
            except FileExistsError:
                pass
            except OSError as e:
                print('{}错误:创建目录[{}]失败；失败原因:{}{}'.format(
                    Fore.RED, out_dir, e, Fore.RESET))
                sys.exit(1)
        config_file = args.config
        if not os.path.exists(config_file):
            print('错误:配置文件不存在')
            sys.exit(0)
        if not os.path.isfile(config_file):
            print('错误:配置文件不是一个文件')
            sys.exit(0)
        with open(config_file, 'r', encoding='utf-8') as f:
            try:
                js = json.loads(f.read())
            except Exception as e:
                print('错误:{}'.format(str(e)))
                sys.exit(0)
        for item in js["apks"]:
            version_code = item['version_code']
            version_name = item['version_name']
            dir = item['project']
            if (not dir) or (not os.path.exists(dir)):
                arg_dir = args.project
                if not arg_dir:
                    arg_dir = os.getcwd()
                if not os.path.exists(arg_dir):
                    print('错误:工程目录不存在')
                    sys.exit(0)
                dir = arg_dir
            property_file = os.path.join(dir, 'gradle.properties')
            if not os.path.exists(property_file):
                print('错误:文件不存在->{}'.format(os.path.abspath(property_file)))
                sys.exit(0)
            flavor = item['flavor']
            print('开始打包:[flavor:{}, version_code:{}, version_name:{}]'.format(
                flavor, version_code, version_name))
            update_gradle_properties(property_file, version_code, version_name)
            run_gradle_build(dir, flavor, out_dir, version_code)
            matched_files = find_files_with_suffix(dir, '.apk')
            for match in matched_files:
                shutil.copy2(match, out_dir)
    except KeyboardInterrupt as e:
        print('用户打断了解析流程...')
        kill(os.getpid())
    except Exception as e:
        print('错误:{}'.format(str(e)))
        kill(os.getpid())
    else:
        print('所有任务执行完成...')
