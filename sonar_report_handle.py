import os
import logging
import pandas as pd
import argparse
from pathlib import Path
import sys
import shutil
import subprocess

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('sonar_report.log')
    ]
)
logger = logging.getLogger('sonar_report')

def add_key_url_column(df):
    """为DataFrame添加key_url列"""
    try:
        # 检查是否存在key列
        if 'key' not in df.columns:
            logger.warning("在表格中未找到key列，跳过处理")
            return df
        
        # 添加key_url列
        df['key_url'] = df['key'].apply(
            lambda key: f"https://sonarqube.mioffice.cn/project/issues?id=MICOCKPIT&open={key}&resolved=false"
        )
        logger.info("成功添加key_url列")
        return df
    except Exception as e:
        logger.error(f"添加key_url列时发生错误: {str(e)}")
        raise

def is_valid_excel(file_path):
    """检查文件是否是有效的Excel文件"""
    try:
        # 检查文件是否存在
        if not os.path.exists(file_path):
            logger.error(f"文件不存在: {file_path}")
            return False

        # 检查文件大小是否为0
        if os.path.getsize(file_path) == 0:
            logger.error(f"文件大小为0: {file_path}")
            return False

        # 检查文件扩展名
        _, ext = os.path.splitext(file_path)
        if ext.lower() not in ['.xlsx', '.xls', '.xlsm', '.csv']:
            logger.warning(f"不支持的文件扩展名: {ext}")
            # 对于CSV文件，我们可以在后面特殊处理，所以返回True
            if ext.lower() == '.csv':
                return True
            return False

        return True
    except Exception as e:
        logger.error(f"验证Excel文件时出错: {str(e)}")
        return False

def read_excel_safe(file_path, sheet_name=None):
    """安全读取Excel文件，尝试不同的引擎和方法"""
    if not is_valid_excel(file_path):
        raise ValueError(f"文件{file_path}不是有效的Excel文件")
    
    # 检查是否为CSV文件
    _, ext = os.path.splitext(file_path)
    if ext.lower() == '.csv':
        logger.info("检测到CSV文件，使用pandas读取")
        try:
            df = pd.read_csv(file_path, encoding='utf-8')
            if sheet_name is None:
                # 创建一个类似ExcelFile的对象，但它只有一个sheet
                class CSVFile:
                    def __init__(self, df):
                        self.df = df
                        self.sheet_names = ['Sheet1']
                return CSVFile(df)
            else:
                return df
        except UnicodeDecodeError:
            # 尝试其他编码
            logger.info("UTF-8编码失败，尝试GBK编码")
            df = pd.read_csv(file_path, encoding='gbk')
            if sheet_name is None:
                class CSVFile:
                    def __init__(self, df):
                        self.df = df
                        self.sheet_names = ['Sheet1']
                return CSVFile(df)
            else:
                return df
    
    # 对于Excel文件，尝试不同的引擎
    engines = ['openpyxl', 'xlrd', 'odf']
    last_error = None
    
    for engine in engines:
        try:
            logger.info(f"尝试使用{engine}引擎读取Excel")
            if sheet_name is None:
                # 读取Excel文件结构
                return pd.ExcelFile(file_path, engine=engine)
            else:
                # 读取特定sheet
                return pd.read_excel(file_path, sheet_name=sheet_name, engine=engine)
        except Exception as e:
            last_error = e
            logger.warning(f"{engine}引擎读取失败: {str(e)}")
    
    # 尝试使用备份方法：复制文件并尝试重新打开
    try:
        logger.info("尝试创建文件副本并重新打开")
        temp_file = file_path + ".temp.xlsx"
        shutil.copy2(file_path, temp_file)
        try:
            if sheet_name is None:
                return pd.ExcelFile(temp_file, engine='openpyxl')
            else:
                return pd.read_excel(temp_file, sheet_name=sheet_name, engine='openpyxl')
        finally:
            # 清理临时文件
            try:
                os.remove(temp_file)
            except:
                pass
    except Exception as e:
        logger.warning(f"创建文件副本失败: {str(e)}")
    
    # 所有方法都失败
    raise ValueError(f"无法读取文件{file_path}，尝试了所有可用方法，但都失败了: {last_error}")

def process_excel_file(excel_path, output_path=None):
    """处理单个Excel文件的所有sheet
    
    Args:
        excel_path: Excel文件路径
        output_path: 输出文件路径，如果为None则覆盖原文件
    """
    logger.info(f"开始处理文件: {excel_path}")
    
    if not os.path.exists(excel_path):
        logger.error(f"文件不存在: {excel_path}")
        return False
    
    try:
        # 确定输出路径
        if output_path is None:
            output_path = excel_path
        else:
            # 确保输出目录存在
            output_dir = os.path.dirname(output_path)
            if output_dir and not os.path.exists(output_dir):
                os.makedirs(output_dir)
                logger.info(f"创建输出目录: {output_dir}")
        
        # 检查文件是否为CSV
        _, ext = os.path.splitext(excel_path)
        if ext.lower() == '.csv':
            logger.info("检测到CSV文件，使用特殊处理方法")
            try:
                # 读取CSV
                df = None
                try:
                    df = pd.read_csv(excel_path, encoding='utf-8')
                except UnicodeDecodeError:
                    df = pd.read_csv(excel_path, encoding='gbk')
                
                # 添加key_url列
                df = add_key_url_column(df)
                
                # 保存结果
                _, out_ext = os.path.splitext(output_path)
                if out_ext.lower() == '.csv':
                    # 保存为CSV
                    df.to_csv(output_path, index=False, encoding='utf-8')
                else:
                    # 保存为Excel
                    with pd.ExcelWriter(output_path, engine='openpyxl') as writer:
                        df.to_excel(writer, sheet_name='Sheet1', index=False)
                
                logger.info(f"CSV文件处理完成，已保存到: {output_path}")
                return True
            except Exception as e:
                logger.error(f"处理CSV文件时出错: {str(e)}")
                import traceback
                logger.error(f"错误详情: {traceback.format_exc()}")
                return False
        
        # 尝试读取Excel
        dataframes = {}
        try:
            # 尝试读取Excel文件结构
            excel_file = read_excel_safe(excel_path)
            sheet_names = excel_file.sheet_names
            logger.info(f"文件{excel_path}包含{len(sheet_names)}个sheet")
            
            # 读取所有sheet
            for sheet_name in sheet_names:
                logger.info(f"读取sheet: {sheet_name}")
                try:
                    df = read_excel_safe(excel_path, sheet_name=sheet_name)
                    # 添加key_url列
                    df = add_key_url_column(df)
                    dataframes[sheet_name] = df
                except Exception as e:
                    logger.error(f"处理sheet {sheet_name}失败: {str(e)}")
        except Exception as e:
            logger.error(f"读取Excel文件结构失败: {str(e)}")
            # 尝试直接读取默认sheet
            logger.info("尝试直接读取默认sheet")
            try:
                df = read_excel_safe(excel_path, sheet_name=0)
                df = add_key_url_column(df)
                dataframes = {'Sheet1': df}
            except Exception as sheet_e:
                logger.error(f"读取默认sheet失败: {str(sheet_e)}")
        
        # 如果没有成功处理任何sheet，则退出
        if not dataframes:
            logger.error("没有成功处理任何sheet，退出处理")
            return False
        
        # 创建一个ExcelWriter来保存结果
        logger.info(f"写入处理后的数据到: {output_path}")
        with pd.ExcelWriter(output_path, engine='openpyxl') as writer:
            for sheet_name, df in dataframes.items():
                logger.info(f"写入sheet: {str(sheet_name)}")
                # 保存到输出Excel文件
                df.to_excel(writer, sheet_name=str(sheet_name), index=False)
        
        logger.info(f"文件处理完成，已保存到: {output_path}")
        return True
    except Exception as e:
        logger.error(f"处理文件{excel_path}时发生错误: {str(e)}")
        import traceback
        logger.error(f"错误详情: {traceback.format_exc()}")
        return False

def process_all_excel_files(input_dir='data', output_dir=None):
    """处理指定目录下的所有Excel文件
    
    Args:
        input_dir: 输入目录，包含待处理的Excel文件
        output_dir: 输出目录，处理后的Excel文件保存位置，如果为None则覆盖原文件
    """
    logger.info(f"开始处理{input_dir}目录下的所有Excel文件")
    
    # 确保输入目录存在
    if not os.path.exists(input_dir):
        logger.error(f"输入目录{input_dir}不存在")
        return False
    
    # 确保输出目录存在
    if output_dir and not os.path.exists(output_dir):
        os.makedirs(output_dir)
        logger.info(f"创建输出目录: {output_dir}")
    
    # 查找所有Excel文件
    excel_files = []
    for file in os.listdir(input_dir):
        if file.endswith('.xlsx') or file.endswith('.xls'):
            excel_files.append(os.path.join(input_dir, file))
    
    if not excel_files:
        logger.warning(f"在{input_dir}目录下未找到Excel文件")
        return False
    
    logger.info(f"找到{len(excel_files)}个Excel文件")
    
    # 处理每个Excel文件
    success_count = 0
    for excel_file in excel_files:
        # 确定输出文件路径
        if output_dir:
            filename = os.path.basename(excel_file)
            output_path = os.path.join(output_dir, filename)
        else:
            output_path = None
        
        if process_excel_file(excel_file, output_path):
            success_count += 1
    
    logger.info(f"处理完成，成功处理{success_count}/{len(excel_files)}个文件")
    return success_count == len(excel_files)

def parse_args():
    """解析命令行参数"""
    parser = argparse.ArgumentParser(description='处理Sonar报告Excel文件，添加key_url列')
    parser.add_argument('-i', '--input', default='data',
                        help='输入目录或单个Excel文件路径 (默认: data)')
    parser.add_argument('-o', '--output', default=None,
                        help='输出目录或文件路径 (默认: 覆盖原文件)')
    return parser.parse_args()

if __name__ == "__main__":
    try:
        logger.info("开始执行Sonar报告处理脚本")
        args = parse_args()
        
        # 检查输入是目录还是文件
        if os.path.isdir(args.input):
            result = process_all_excel_files(args.input, args.output)
        else:
            # 单个文件处理
            output_path = args.output
            
            # 如果输出路径是目录，则在目录中创建与输入文件同名的文件
            if output_path and os.path.isdir(output_path) or output_path and output_path.endswith(os.sep):
                # 确保目录存在
                if not os.path.exists(output_path):
                    os.makedirs(output_path)
                    logger.info(f"创建输出目录: {output_path}")
                
                # 在目录中使用原始文件名
                filename = os.path.basename(args.input)
                output_path = os.path.join(output_path, filename)
                logger.info(f"输出路径是目录，将使用完整路径: {output_path}")
            
            result = process_excel_file(args.input, output_path)
        
        if result:
            logger.info("Excel文件处理成功")
        else:
            logger.warning("Excel文件处理失败，请查看日志了解详情")
    except Exception as e:
        logger.error(f"脚本执行过程中发生错误: {str(e)}")
