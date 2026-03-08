# -*- coding=utf-8

import os
import sys
import argparse
import subprocess
import logging
import shutil
import pandas as pd
import asyncio
import aiohttp
import time
import psutil
import json
import re
import traceback

logging.basicConfig(
    level=logging.INFO,
    format="{asctime}[{levelname}] {message}",
    handlers=[
        logging.StreamHandler(sys.stdout),
    ],
    style="{",
)
logger = logging.getLogger("logger")

class LogcatFilter(logging.Filter):
    def __init__(self, pattern="*"):
        super().__init__()
        self._pattern = re.compile(pattern)

    def filter(self, record):
        message = record.getMessage()
        return self._pattern.search(message) is not None

def process_args():
    parser = argparse.ArgumentParser(description="发起一轮评测")
    parser.add_argument("--xiaoai_apk", help="指定小爱apk所在路径", required=False)
    parser.add_argument(
        "--wakeup_apk", help="指定唤醒服务apk所在路径", required=False
    )
    parser.add_argument("--device", help="指定要安装到哪个设备", required=False)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument(
        "--pcm_list_http", help="用于指定pcm文件集合, url集合", required=False
    )
    group.add_argument(
        '--pcm_list_local', help="用于指定pcm文件集合，本地路径", required=False
    )
    parser.add_argument(
        "--interval",
        help="指定评测case之间的时间间隔，单位（毫秒）",
        required=False,
        default=30000,
    )
    parser.add_argument("--xiaoai_config", help="小爱apk评测相关配置", required=True)
    parser.add_argument(
        "--logcat_filter", help="开启评测后,日志过滤器(支持正则)", required=False
    )
    parser.add_argument("--output", help="结果文件保存目录", required=False)
    parser.add_argument(
        "--clear", action="store_true", help="是否清除之前的生成目录", required=False
    )
    parser.add_argument(
        "--debug", action="store_true", help="是否以debug的形式运行", required=False
    )
    return parser.parse_args()


async def logcat(args):
    logger.info(f'{ "--------------------" * 2 } logcat { "--------------------" * 2 }')
    cmd = []
    cmd.append("adb")
    if args.device:
        cmd.append("-s")
        cmd.append(f"{args.device}")
    cmd.append("logcat")
    cmd.append("-c")
    success, message = await exec_cmd(os.getcwd(), cmd, False)
    if not success:
        logger.error(f"执行命令失败:[{' '.join(cmd)}], {message}")
        raise AssertionError(f"logcat error:{message}")
    cmd.clear()
    cmd.append("adb")
    if args.device:
        cmd.append("-s")
        cmd.append(f"{args.device}")
    cmd.append("logcat")
    success, message = await exec_cmd(os.getcwd(), cmd, False)
    if not success:
        logger.error(f"执行命令失败:[{' '.join(cmd)}], {message}")
        raise AssertionError(f"logcat error:{message}")


async def push_pcm_file(args, pcm_file):
    cmd = []
    cmd.append("adb")
    if args.device:
        cmd.append("-s")
        cmd.append(f"{args.device}")
    cmd.append("push")
    cmd.append(pcm_file)
    cmd.append("/data/local/tmp/")
    success, message = await exec_cmd(os.getcwd(), cmd)
    if not success:
        logger.error(f"文件推送失败:{os.path.basename(str(pcm_file))}, {message}")
        raise AssertionError(f"logcat error:{message}")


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


async def get_current_user_id():
    cmd = []
    cmd.append("adb")
    if args.device:
        cmd.append("-s")
        cmd.append(f"{args.device}")
    cmd.append("shell")
    cmd.append("am")
    cmd.append("get-current-user")
    success, message = await exec_cmd(os.getcwd(), cmd)
    if not success:
        logger.error(f"执行命令失败:[{' '.join(cmd)}], {message}")
        raise AssertionError(f"{message}")
    if not message:
        logger.error(f"执行命令失败:[{' '.join(cmd)}], 成功了，但是没有捕获到任何输出")
        raise AssertionError(f"命令执行成功了，但是没有任何输出")
    user_ids = re.findall(r"\d+", message)
    if not user_ids:
        logger.error(
            f"执行命令失败:[{' '.join(cmd)}], 成功了，有输出，但是没有任何整数输出"
        )
        raise AssertionError(f"命令执行成功了，但是没有任何整数输出")
    return user_ids[0]


async def pull_result_for_wakeup(args, evaluate_id):
    user_id = await get_current_user_id()
    logger.info(f"获取到当前用户id:{user_id}")
    output = os.path.join(args.output, "wakeup")
    if not os.path.exists(output):
        os.mkdir(output)
    if not os.path.exists(output):
        logger.error(f"pull_result_for_wakeup: 创建输出目录失败")
        return False
    cmd = []
    cmd.append("adb")
    if args.device:
        cmd.append("-s")
        cmd.append(f"{args.device}")
    cmd.append("pull")
    cmd.append(
        f"/data/user/{user_id}/com.xiaomi.wakeupservice/cache/autotest/result/{evaluate_id}.json"
    )
    cmd.append(output)
    success, message = await exec_cmd(os.getcwd(), cmd)
    if not success:
        err_msg = f"cmd:{' '.join(cmd)} failed, {message}"
        logger.error(err_msg)
        raise AssertionError(err_msg)
    return True


async def pull_result_for_xiaoai(args, evaluate_id):
    user_id = await get_current_user_id()
    logger.info(f"获取到当前用户id:{user_id}")
    output = os.path.join(args.output, "xiaoai")
    if not os.path.exists(output):
        os.mkdir(output)
    if not os.path.exists(output):
        logger.error(f"pull_result_for_wakeup: 创建输出目录失败")
        return False
    cmd = []
    cmd.append("adb")
    if args.device:
        cmd.append("-s")
        cmd.append(f"{args.device}")
    cmd.append("pull")
    cmd.append(
        f"/data/user/{user_id}/com.mi.car.voiceassist/cache/autotest/result/{evaluate_id}.json"
    )
    cmd.append(output)
    success, message = await exec_cmd(os.getcwd(), cmd)
    if not success:
        err_msg = f"cmd:{' '.join(cmd)} failed, {message}"
        logger.error(err_msg)
        raise AssertionError(err_msg)
    return True


async def pull_result(args, evaluate_id):
    tasks = []
    tasks.append(pull_result_for_wakeup(args, evaluate_id))
    tasks.append(pull_result_for_xiaoai(args, evaluate_id))
    success = False
    try:
        while not success:
            await asyncio.wait(tasks, return_when=asyncio.ALL_COMPLETED)
            success = True
    except AssertionError:
         logger.warning("拉取结果失败，5秒后重试")
         await asyncio.sleep(5)


async def fire_xiaoai_alive():
    cmd = []
    cmd.append("adb")
    if args.device:
        cmd.append("-s")
        cmd.append(f"{args.device}")
    cmd.append("shell")
    cmd.append("am")
    cmd.append("startservice")
    cmd.append("-a")
    cmd.append("android.intent.action.MI_CAR_VOICE_EVALUATE_TRIGGER_INIT")
    cmd.append("-n")
    cmd.append("com.mi.car.voiceassist/com.mi.car.voiceassist.evaluate.EvaluateService")
    success, message = await exec_cmd(os.getcwd(), cmd)
    if not success:
        logger.error(f"拉活小爱失败:{message}")
        raise AssertionError(f"拉活小爱失败:{message}")


async def fire_evaluate_config_update(args):
    xiaoai_config = args.xiaoai_config
    if not os.path.exists(xiaoai_config):
        logger.error("小爱评测配置文件不存在")
        raise AssertionError("fire_evaluate_and_logcat:小爱评测配置文件不存在")
    cmd = []
    cmd.append("adb")
    if args.device:
        cmd.append("-s")
        cmd.append(f"{args.device}")
    cmd.append("shell")
    cmd.append("am")
    cmd.append("startservice")
    cmd.append("-a")
    cmd.append("android.intent.action.MI_CAR_VOICE_EVALUATE_UPDATE_CONFIG")
    cmd.append("-n")
    cmd.append("com.mi.car.voiceassist/com.mi.car.voiceassist.evaluate.EvaluateService")
    with open(xiaoai_config, "r") as file:
        logger.debug("--- 1 ----")
        config = json.load(file)
        if "supportOffline" in config.keys():
            logger.debug("--- 2 ----")
            if config.get("supportOffline") is not None:
                cmd.append("--ez")
                cmd.append("support_offline")
                value = config.get("supportOffline")
                if value:
                    cmd.append("true")
                else:
                    cmd.append("false")
        if "use_online_in_offline_mode" in config.keys():
            logger.debug("--- 3 ----")
            if config.get("use_online_in_offline_mode") is not None:
                cmd.append("--ez")
                cmd.append("use_online_in_offline_mode")
                value = config.get("use_online_in_offline_mode")
                if value:
                    cmd.append("true")
                else:
                    cmd.append("false")
        if "offline_mode" in config.keys():
            logger.debug("--- 4 ----")
            if config.get("offline_mode") is not None:
                cmd.append("--ei")
                cmd.append("offline_mode")
                cmd.append(str(config.get("offline_mode")))
        if "UA_xaee" in config.keys():
            logger.debug("--- 5 ----")
            if config.get("UA_xaee") is not None:
                cmd.append("--ez")
                cmd.append("UA_xaee")
                if config.get("UA_xaee"):
                    cmd.append("true")
                else:
                    cmd.append("false")
        if "env" in config.keys():
            logger.debug("--- 6 ----")
            if config.get("env") is not None:
                cmd.append("--es")
                cmd.append("env")
                cmd.append(f"'{config.get('env')}'")
    success, message = await exec_cmd(os.getcwd(), cmd)
    if not success:
        logger.error(f"评测配置(小爱)更新失败:{message}")
        raise AssertionError(f"评测配置(小爱)更新失败:{message}")


async def fire_evaluate_with_config_update(args, pcm_files, zones):
    await fire_evaluate_config_update(args)
    await asyncio.sleep(5)
    await fire_xiaoai_alive()
    await asyncio.sleep(5)
    return await fire_evaluate(args, pcm_files, zones)

async def fire_evaluate(args, pcm_files, zones):
    evaluate_ids = []
    cmd = []
    for index, (pcm, zone) in enumerate(zip(pcm_files, zones) , start=1):
        cmd.clear()
        evaluate_id = int(time.time() * 1000)
        logger.info(f"发起第{index}次评测，评测ID:{evaluate_id}, pcm: {pcm}, zone: {zone}")
        cmd.append("adb")
        if args.device:
            cmd.append("-s")
            cmd.append(f"{args.device}")
        cmd.append("shell")
        cmd.append("am")
        cmd.append("startservice")
        cmd.append("-a")
        cmd.append("com.xiaomi.wakeupservice.EvaluateService.CASE")
        cmd.append("-n")
        cmd.append("com.xiaomi.wakeupservice/com.xiaomi.wakeupservice.EvaluateService")
        cmd.append("--es")
        cmd.append("pcmPath")
        cmd.append(f'"/data/local/tmp/{os.path.basename(pcm)}"')
        cmd.append("--es")
        cmd.append("evaluate_id")
        cmd.append(f'"{evaluate_id}"')
        cmd.append("--ei")
        cmd.append("seatSignal")
        cmd.append(f'{zone}')
        cmd.append('--ei')
        cmd.append("timeout")
        cmd.append('25000')
        success, message = await exec_cmd(os.getcwd(), cmd)
        if not success:
            logger.error(f"评测ID:{evaluate_id}, 发起失败:{message}")
            raise AssertionError(f"发起评测失败:{evaluate_id}, {message}")
        else:
            evaluate_ids.append(evaluate_id)
        if args.interval and int(args.interval) > 0:
            await asyncio.sleep(int(args.interval) / 1000)
    return evaluate_ids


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


async def download_file(session, url, download_path):
    try:
        async with session.get(url) as response:
            if response.status == 200:
                download_file_path = os.path.join(download_path, url.split("/")[-1])
                with open(download_file_path, "wb") as f:
                    while True:
                        chunk = await response.content.read(8192)
                        if not chunk:
                            break
                        f.write(chunk)
                logger.info(f"文件已成功下载并保存为 {download_file_path}")
                return download_file_path  # 返回下载的文件名
            else:
                logger.error(f"无法下载文件，HTTP状态码: {response.status}")
                return None
    except Exception as e:
        logger.error(f"下载文件时发生错误: {str(e)}")
        return None


async def download_files_concurrently(urls, download_path):
    async with aiohttp.ClientSession() as session:
        tasks = [download_file(session, url, download_path) for url in urls]
        results = await asyncio.gather(*tasks)
        return results  # 返回所有结果


def kill(pid):
    pp = psutil.Process(pid)
    for cp in pp.children(recursive=True):
        cp.kill()
    pp.kill()

async def prepare_env():
    cmd = []
    cmd.append("adb")
    if args.device:
        cmd.append("-s")
        cmd.append(f"{args.device}")
    cmd.append("root")
    success, message = await exec_cmd(os.getcwd(), cmd)
    if not success:
        error_msg = f"cmd:[{' '.join(cmd)}] execute failed: {message}"
        logger.error(error_msg)
        raise AssertionError(error_msg)
    cmd.clear()
    cmd.append("adb")
    if args.device:
        cmd.append("-s")
        cmd.append(f"{args.device}")
    cmd.append("shell")
    cmd.append("setenforce")
    cmd.append("0")
    success, message = await exec_cmd(os.getcwd(), cmd)
    if not success:
        error_msg = f"cmd:[{' '.join(cmd)}] execute failed: {message}"
        logger.error(error_msg)
        raise AssertionError(error_msg)
    cmd.clear()
    cmd.append("adb")
    if args.device:
        cmd.append("-s")
        cmd.append(f"{args.device}")
    cmd.append("shell")
    cmd.append("setprop")
    cmd.append("persist.log.tag.VoiceMain")
    cmd.append("D")
    success, message = await exec_cmd(os.getcwd(), cmd)
    if not success:
        error_msg = f"cmd:[{' '.join(cmd)}] execute failed: {message}"
        logger.error(error_msg)
        raise AssertionError(error_msg)
    cmd.clear()
    cmd.append("adb")
    if args.device:
        cmd.append("-s")
        cmd.append(f"{args.device}")
    cmd.append("shell")
    cmd.append("mkdir")
    user_id = await get_current_user_id()
    cmd.append("-p")
    cmd.append(f"/data/user/{user_id}/com.mi.car.voiceassist/cache/autotest/pcm/")
    success, message = await exec_cmd(os.getcwd(), cmd)
    if not success:
        error_msg = f"cmd:[{' '.join(cmd)}] execute failed: {message}"
        logger.error(error_msg)
    cmd.clear()
    cmd.append("adb")
    if args.device:
        cmd.append("-s")
        cmd.append(f"{args.device}")
    cmd.append("shell")
    cmd.append("mkdir")
    cmd.append("-p")
    user_id = await get_current_user_id()
    cmd.append(f"/data/user/{user_id}/com.xiaomi.wakeupservice/cache/autotest/result/")
    success, message = await exec_cmd(os.getcwd(), cmd)
    if not success:
        error_msg = f"cmd:[{' '.join(cmd)}] execute failed: {message}"
        logger.error(error_msg)
    cmd.clear()
    cmd.append("adb")
    if args.device:
        cmd.append("-s")
        cmd.append(f"{args.device}")
    cmd.append("shell")
    cmd.append("mkdir")
    cmd.append("-p")
    user_id = await get_current_user_id()
    cmd.append(f"/data/user/{user_id}/com.mi.car.voiceassist/cache/autotest/result/")
    success, message = await exec_cmd(os.getcwd(), cmd)
    if not success:
        error_msg = f"cmd:[{' '.join(cmd)}] execute failed: {message}"
        logger.error(error_msg)
    

async def evaluate(args, pcm_files, zones):
    done, pending = await asyncio.wait({asyncio.create_task(logcat(args)), fire_evaluate_with_config_update(args, pcm_files, zones)}, return_when=asyncio.FIRST_COMPLETED)
    for d in pending:
        d.cancel()
    for d in done:
        return d.result()

if __name__ == "__main__":
    args = process_args()
    try:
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
        if args.debug:
            logger.setLevel(logging.DEBUG)
        logger.addHandler(logging.FileHandler(f"{os.path.join(output, 'log.txt')}", mode="w", encoding="utf-8"))
        wakeup_apk_path = args.wakeup_apk
        if wakeup_apk_path and os.path.exists(wakeup_apk_path):
            logger.info(f"开始安装唤醒服务apk:{os.path.basename(wakeup_apk_path)}")
            asyncio.get_event_loop().run_until_complete(
                install_apk(args, wakeup_apk_path)
            )
            logger.info(f"唤醒服务apk安装完成...")
        xiaoai_apk_path = args.xiaoai_apk
        if xiaoai_apk_path and os.path.exists(xiaoai_apk_path):
            logger.info(f"开始安装小爱apk:{os.path.basename(xiaoai_apk_path)}")
            asyncio.get_event_loop().run_until_complete(
                install_apk(args, xiaoai_apk_path)
            )
            logger.info(f"小爱apk安装成功...")
        logger.info("开始拉取音频文件")
        isHttp = True if args.pcm_list_http else False 
        pcm_list_path = args.pcm_list_http if args.pcm_list_http else args.pcm_list_local
        if not os.path.exists(pcm_list_path):
            logger.error(f"pcm_list路径不存在")
            kill(os.getpid())
        logger.info(f"path:{pcm_list_path}")
        df = pd.read_excel(pcm_list_path)
        urls = list(df.values[:, 0])
        if isHttp:
            logger.info(f"download_urls:{','.join(urls)}")
        else:
            logger.info(f"local_paths:{','.join(urls)}")
        if not urls:
            logger.error(f"excel文件:{os.path.basename(pcm_list_path)}中的数据为空")
            kill(os.getpid())
        zones = list(df.values[:,1])
        logger.info(f"zones: {zones}")
        if isHttp:
            download_dir = os.path.join(output, "downloads")
            if os.path.isfile(download_dir):
                os.remove(download_dir)
            if not os.path.exists(download_dir):
                os.mkdir(download_dir)
            if not os.path.exists(download_dir):
                logger.error(f"pcm下载目录创建失败")
                kill(os.getpid())
            results = asyncio.get_event_loop().run_until_complete(
                download_files_concurrently(urls, download_dir)
            )
            successes = [result for result in results if result is not None]
            if len(successes) != len(urls):
                logger.error(f"音频文件下载失败")
                kill(os.getpid())
        else:
            results = urls
        logger.info('准备环境')
        asyncio.get_event_loop().run_until_complete(prepare_env())
        logger.info("音频文件下载完成, 开始推送音频文件...")
        for path in results:
            logger.info(f"开始推送文件:{os.path.basename(str(path))}")
            asyncio.get_event_loop().run_until_complete(push_pcm_file(args, path))
            logger.info(f"完成推送文件:{os.path.basename(str(path))}")
        logger.info("所有音频文件推送完成...")
        logcat_filter = None
        if args.logcat_filter:
            logcat_filter = LogcatFilter(args.logcat_filter)
            logger.addFilter(logcat_filter)
        evaluate_ids = asyncio.get_event_loop().run_until_complete(evaluate(args, results, zones))
        if logcat_filter:
            logger.removeFilter(logcat_filter)
        if evaluate_ids:
            for evaluate_id in evaluate_ids:
                asyncio.get_event_loop().run_until_complete(
                    pull_result(args, evaluate_id)
                )
        else:
            logger.error("评测没有返回任何结果")
        logger.info(f"打开输出目录..")
        # asyncio.get_event_loop().run_until_complete(do_explorer(args))
        os.startfile(output)
    except KeyboardInterrupt as e:
        logger.error("用户打断了执行流程...")
        kill(os.getpid())
    except Exception as e:
        if args.debug:
            logger.error(traceback.format_exc())
        kill(os.getpid())
    else:
        logger.info("任务执行成功...")
        kill(os.getpid())