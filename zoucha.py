# -*- coding=utf-8

import os
import sys
import argparse
import subprocess
import logging
import shutil
import asyncio
import psutil
import time
from datetime import datetime
import re

logging.basicConfig(
    level=logging.INFO,
    format="{asctime}[{levelname}] {message}",
    handlers=[
        logging.StreamHandler(sys.stdout),
    ],
    style="{",
)
logger = logging.getLogger("logger")


def kill(pid):
    pp = psutil.Process(pid)
    for cp in pp.children(recursive=True):
        cp.kill()
    pp.kill()


async def exec_cmd(cwd, cmd, short_cmd=True):
    cmd = " ".join(cmd)
    logger.info(f"exec_cmd:{cmd}")
    try:
        process = await asyncio.create_subprocess_shell(
            cmd, shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=cwd
        )
        stdouts = []
        stderrs = []
        if process.stdout:
            async for line in process.stdout:
                try:
                    stdout_line = line.decode().strip()
                except:
                    stdout_line = None
                if short_cmd and stdout_line:
                    stdouts.append(stdout_line)
                logger.info(stdout_line)
        if process.stderr:
            async for line in process.stderr:
                try:
                    stderr_line = line.decode().strip()
                except:
                    stderr_line = None
                if stderr_line:
                    stderrs.append(stderr_line)
        exit_code = await process.wait()
        if exit_code != 0:
            return False, f"[{exit_code}:{','.join((stderrs))}]"
        else:
            if short_cmd:
                return True, ",".join(stdouts)
            else:
                return True, ""
    finally:
        try:
            process.stderr.close()
        except Exception:
            ...
        try:
            process.stdout.close()
        except Exception:
            ...


def process_args():
    parser = argparse.ArgumentParser(description="ui走查")
    parser.add_argument("--apk", help="指定小爱apk所在路径", required=False)
    parser.add_argument("--device", help="指定要安装到哪个设备", required=False)
    parser.add_argument(
        "--page", help="指定要启动activity的完整包名+类名", required=True
    )
    parser.add_argument(
        "--type", help="指定截图的类型（图片-0/视频-1）", required=False, default=0
    )
    parser.add_argument("--duration", help="指定录制时长", required=False, default=5000)
    parser.add_argument(
        "--delay",
        help="指定安装完成后，延迟多长时间进行截图/截屏操作",
        required=False,
        default=5000,
    )
    parser.add_argument("--output", help="结果文件保存目录", required=False)
    parser.add_argument(
        "--clear", action="store_true", help="是否清除之前的生成目录", required=False
    )
    return parser.parse_args()


def delete_file_safely(file, keep_self=False):
    if not os.path.exists(file):
        return
    if os.path.isfile(file):
        try:
            os.remove(file)
        except Exception as e:
            logger.error(f"删除文件失败:{str(e)}")
    else:
        try:
            if not keep_self:
                shutil.rmtree(file)
            else:
                for f in os.listdir(file):
                    if f != "." and f != "..":
                        if os.path.isdir(f):
                            shutil.rmtree(f)
                        else:
                            os.remove(f)
        except Exception as e:
            logger.error(f"删除目录失败:{str(e)}")


async def install_apk(args, apk_path):
    cmd = []
    cmd.append("adb")
    if args.device:
        cmd.append("-s")
        cmd.append(f"{args.device}")
    cmd.append("install")
    cmd.append("-d")
    cmd.append("-t")
    cmd.append("-r")
    cmd.append(apk_path)
    success, message = await exec_cmd(os.getcwd(), cmd)
    if not success:
        logger.error(f"执行命令失败:[{' '.join(cmd)}], {message}")
        raise AssertionError(f"logcat error:{message}")


async def launch_page(args):
    cmd = []
    cmd.append("adb")
    if args.device:
        cmd.append("-s")
        cmd.append(f"{args.device}")
    cmd.append("shell")
    cmd.append("am")
    cmd.append("start")
    cmd.append(f"'{args.page}'")
    success, message = await exec_cmd(os.getcwd(), cmd)
    if not success:
        logger.error(f"执行命令失败:[{' '.join(cmd)}], {message}")
        raise AssertionError(f"logcat error:{message}")


async def do_screen_snap(args):
    cmd = []
    cmd.append("adb")
    save_path = None
    if args.device:
        cmd.append("-s")
        cmd.append(f"{args.device}")
    cmd.append("shell")
    if int(args.type) == 0:
        cmd.append("screencap")
        cmd.append("-p")
        save_path = f"/sdcard/screenshot_{datetime.fromtimestamp(time.time()).strftime('%Y_%m_%d_%H_%M_%S')}.png"
        cmd.append(save_path)
        logger.debug("do_screen_snap -- 1 --")
        success, message = await exec_cmd(os.getcwd(), cmd)
        logger.debug("do_screen_snap -- 2 --")
        if not success:
            logger.error(f"执行命令失败:[{' '.join(cmd)}], {message}")
            raise AssertionError(f"logcat error:{message}")
    else:
        cmd.append("screenrecord")
        save_path = f"/sdcard/screenshot_{datetime.fromtimestamp(time.time()).strftime('%Y_%m_%d_%H_%M_%S')}.mp4"
        cmd.append(save_path)
        tasks = []
        tasks.append(exec_cmd(os.getcwd(), cmd))
        tasks.append(do_stop_screen_shot(args))
        done, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        for d in done:
            await d
            break
        for p in pending:
            logger.info(
                f"{'--------------------' * 2} cancel {'--------------------' * 2}"
            )
            p.cancel()
    return save_path


async def do_stop_screen_shot(args):
    if args.type != 0:
        await asyncio.sleep(args.duration / 1000)
    pid = await get_screenrecord_pid()
    logger.info(f"获取到进程id{pid}")
    cmd = []
    cmd.append("adb")
    if args.device:
        cmd.append("-s")
        cmd.append(f"{args.device}")
    cmd.append("shell")
    cmd.append("kill")
    cmd.append(f"{pid}")
    success, message = await exec_cmd(os.getcwd(), cmd)
    if not success:
        logger.error(f"执行命令失败:[{' '.join(cmd)}], {message}")
        raise AssertionError(f"logcat error:{message}")


async def get_screenrecord_pid():
    cmd = []
    cmd.append("adb")
    if args.device:
        cmd.append("-s")
        cmd.append(f"{args.device}")
    cmd.append("shell")
    cmd.append("ps")
    cmd.append("|")
    cmd.append("findstr")
    cmd.append("screenrecord")
    success, message = await exec_cmd(os.getcwd(), cmd)
    if not success:
        logger.error(f"执行命令失败:[{' '.join(cmd)}], {message}")
        raise AssertionError(f"logcat error:{message}")
    ss = message.split()
    if len(ss) > 1:
        return get_first_integer(ss[1])
    raise AssertionError(f"未找到进程id")


def get_first_integer(s):
    # 使用正则表达式查找第一个整数
    match = re.search(r"\d+", s)
    if match:
        # 如果找到，返回匹配的整数部分
        return int(match.group())
    else:
        # 如果没有找到整数，返回 None
        return None


async def do_pull_result(args, save_path):
    cmd = []
    cmd.append("adb")
    if args.device:
        cmd.append("-s")
        cmd.append(f"{args.device}")
    cmd.append("pull")
    cmd.append(f"{save_path}")
    cmd.append(output)
    success, message = await exec_cmd(os.getcwd(), cmd)
    if not success:
        err_msg = f"cmd:{' '.join(cmd)} failed, {message}"
        logger.error(err_msg)
        raise AssertionError(err_msg)
    return True


async def do_explorer(args):
    cmd = []
    cmd.append("explorer")
    cmd.append(f"{args.output}")
    success, message = await exec_cmd(os.getcwd(), cmd)
    if not success:
        err_msg = f"cmd:{' '.join(cmd)} failed, {message}"
        logger.error(err_msg)
        raise AssertionError(err_msg)
    return True


if __name__ == "__main__":
    try:
        args = process_args()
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
        else:
            if args.clear:
                delete_file_safely(output, True)
        logger.addHandler(
            logging.FileHandler(
                f"{os.path.join(output, 'log.txt')}", mode="w", encoding="utf-8"
            )
        )
        # step 1 : 开始安装唤醒服务apk
        apk_path = args.apk
        if apk_path:
            if not os.path.exists(apk_path):
                logger.error(f"apk不存在")
                kill(os.getpid())
            logger.info(f"开始安装apk:{os.path.basename(apk_path)}")
            asyncio.get_event_loop().run_until_complete(install_apk(args, apk_path))
            logger.info(f"apk安装完成...")
        asyncio.get_event_loop().run_until_complete(launch_page(args))
        logger.info(f"启动界面:{args.page}完成...")
        asyncio.get_event_loop().run_until_complete(
            asyncio.sleep(int(args.delay) / 1000)
        )
        type = int(args.type)
        if type == 0:
            logger.info(f"开始截图")
        else:
            logger.info(f"开始录制视频")
        save_path = asyncio.get_event_loop().run_until_complete(do_screen_snap(args))
        if type == 0:
            logger.info(f"截图命令执行成功，返回值:{save_path}")
        else:
            logger.info(f"录制视频命令执行成功，返回值:{save_path}")
        asyncio.get_event_loop().run_until_complete(asyncio.sleep(2))
        logger.info(f"开始拉取结果数据")
        asyncio.get_event_loop().run_until_complete(do_pull_result(args, save_path))
        logger.info(f"打开输出目录..")
        # asyncio.get_event_loop().run_until_complete(do_explorer(args))
        os.startfile(output)
    except KeyboardInterrupt as e:
        logger.error("用户打断了执行流程...")
        kill(os.getpid())
    except Exception as e:
        logger.error("任务执行失败:{}".format(str(e)))
        kill(os.getpid())
    else:
        logger.info("任务执行成功...")
        kill(os.getpid())
