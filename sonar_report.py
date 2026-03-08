import logging
from sonarqube import SonarQubeClient
import argparse
import pandas as pd
import os
from datetime import datetime

def fetch_sonar_issues(sonar_url, token, project_key, issue_type):
    """Fetches issues of a specific type from SonarQube with pagination."""
    logging.info(f"Connecting to SonarQube server at {sonar_url} to fetch {issue_type}s")
    sonar = SonarQubeClient(sonarqube_url=sonar_url, token=token)
    logging.info(f"Fetching {issue_type}s for project: {project_key}")

    all_issues = []
    page = 1
    # SonarQube API max page size is 500, using it can reduce API calls
    page_size = 500

    while True:
        logging.info(f"Fetching {issue_type}s - page {page}...")
        try:
            issues_response = sonar.issues.search_issues(
                componentKeys=project_key,
                types=issue_type,
                p=page,
                ps=page_size
            )

            if not (isinstance(issues_response, dict) and 'issues' in issues_response):
                logging.error(f"Unexpected response structure for {issue_type}s page {page}. Expected dict with 'issues' key.")
                logging.info("Response received: %s", issues_response)
                break # Stop fetching if the structure is wrong

            current_page_issues = issues_response.get('issues', [])
            all_issues.extend(current_page_issues)

            total_issues = issues_response.get('total', 0)
            current_ps = issues_response.get('ps', page_size)
            current_p = issues_response.get('p', page)

            # Check if the current page was empty OR if we've fetched all expected issues
            if not current_page_issues or (current_p * current_ps) >= total_issues:
                logging.info(f"Fetched last page ({page}) for {issue_type}s. Total issues found: {len(all_issues)}")
                break # Exit loop

            page += 1

        except Exception as e:
            logging.error(f"Error fetching {issue_type}s page {page}: {e}")
            break # Stop fetching on error

    if not all_issues:
        logging.warning(f"No {issue_type} issues found after fetching all pages.")
        return pd.DataFrame()

    logging.info(f"Successfully fetched a total of {len(all_issues)} {issue_type} issues.")
    df = pd.DataFrame(all_issues)
    if not df.empty:
        # Log available columns for the first time we get data for this type
        if page == 1 and len(all_issues) > 0:
             logging.info(f"Available columns in fetched {issue_type} issues: {df.columns.tolist()}")
    return df

def fetch_coverage_metrics(sonar_url, token, project_key):
    """获取代码覆盖率指标"""
    logging.info(f"Fetching coverage metrics for project: {project_key}")
    sonar = SonarQubeClient(sonarqube_url=sonar_url, token=token)
    
    try:
        # 获取覆盖率相关指标
        metrics = [
            'coverage',  # 行覆盖率
            'branch_coverage',  # 分支覆盖率
            'line_coverage',  # 行覆盖率
            'lines_to_cover',  # 需要覆盖的总行数
            'uncovered_lines',  # 未覆盖的行数
            'conditions_to_cover',  # 需要覆盖的条件数
            'uncovered_conditions'  # 未覆盖的条件数
        ]
        
        try:
            # 存储所有模块的覆盖率数据
            all_coverage_data = []
            
            # 尝试获取子模块的指标
            try:
                # 使用基础的API获取子模块
                base_url = sonar_url.rstrip('/')
                
                # 使用与SonarQubeClient相同的认证方式
                auth = (token, '')
                
                # 获取项目结构
                import requests
                response = requests.get(
                    f"{base_url}/api/components/tree",
                    params={
                        'component': project_key,
                        'strategy': 'children'
                    },
                    auth=auth
                )
                
                if response.status_code == 200:
                    components = response.json().get('components', [])
                    for component in components:
                        try:
                            # 获取子模块的指标
                            component_measures = sonar.measures.get_component_with_specified_measures(
                                component=component['key'],
                                metricKeys=','.join(metrics)
                            )
                            
                            if component_measures and 'component' in component_measures:
                                module_data = {'模块名称': component.get('name', '未知模块')}
                                for measure in component_measures['component'].get('measures', []):
                                    metric = measure.get('metric')
                                    value = measure.get('value')
                                    if metric == 'coverage':
                                        module_data['总覆盖率 (%)'] = float(value)
                                    elif metric == 'branch_coverage':
                                        module_data['分支覆盖率 (%)'] = float(value)
                                    elif metric == 'line_coverage':
                                        module_data['行覆盖率 (%)'] = float(value)
                                    elif metric == 'lines_to_cover':
                                        module_data['需要覆盖的总行数'] = int(value)
                                    elif metric == 'uncovered_lines':
                                        module_data['未覆盖的行数'] = int(value)
                                    elif metric == 'conditions_to_cover':
                                        module_data['需要覆盖的条件数'] = int(value)
                                    elif metric == 'uncovered_conditions':
                                        module_data['未覆盖的条件数'] = int(value)
                                
                                all_coverage_data.append(module_data)
                        except Exception as e:
                            logging.warning(f"处理模块 {component.get('name', '未知模块')} 的指标时出错: {e}")
                            continue
                else:
                    logging.warning(f"获取项目结构失败: {response.status_code} - {response.text}")
            except Exception as e:
                logging.warning(f"获取子模块信息时出错: {e}")
            
            if not all_coverage_data:
                logging.warning("未获取到任何模块的覆盖率数据")
                return pd.DataFrame()
            
            # 创建DataFrame
            df = pd.DataFrame(all_coverage_data)
            
            # 添加总计行
            if len(all_coverage_data) > 1:
                total_row = {
                    '模块名称': '总计',
                    '总覆盖率 (%)': df['总覆盖率 (%)'].mean(),
                    '分支覆盖率 (%)': df['分支覆盖率 (%)'].mean(),
                    '行覆盖率 (%)': df['行覆盖率 (%)'].mean(),
                    '需要覆盖的总行数': df['需要覆盖的总行数'].sum(),
                    '未覆盖的行数': df['未覆盖的行数'].sum(),
                    '需要覆盖的条件数': df['需要覆盖的条件数'].sum(),
                    '未覆盖的条件数': df['未覆盖的条件数'].sum()
                }
                df = pd.concat([df, pd.DataFrame([total_row])], ignore_index=True)
            
            logging.info(f"成功获取 {len(all_coverage_data)} 个模块的覆盖率指标")
            return df
            
        except Exception as e:
            logging.error(f"获取模块信息时出错: {e}")
            return pd.DataFrame()
        
    except Exception as e:
        logging.error(f"获取覆盖率指标时出错: {e}")
        return pd.DataFrame()

def main():
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s %(levelname)s %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    parser = argparse.ArgumentParser(description="Fetch and parse SonarQube metrics (Code Smells, Bugs, Vulnerabilities) using python-sonarqube-api.")
    parser.add_argument('--sonar_url', required=True, help='SonarQube server URL, e.g., http://localhost:9000')
    parser.add_argument('--project_key', required=True, help='SonarQube project key')
    parser.add_argument('--token', required=True, help='SonarQube API token')
    parser.add_argument('--output', required=False, help='Output directory for Excel file')
    args = parser.parse_args()

    issue_types_to_fetch = ['CODE_SMELL', 'BUG', 'VULNERABILITY']
    all_dataframes = {}

    # 获取代码覆盖率指标
    coverage_df = fetch_coverage_metrics(args.sonar_url, args.token, args.project_key)
    if not coverage_df.empty:
        all_dataframes['COVERAGE'] = coverage_df

    # 获取其他问题类型
    for issue_type in issue_types_to_fetch:
        df = fetch_sonar_issues(args.sonar_url, args.token, args.project_key, issue_type)
        if not df.empty:
            all_dataframes[issue_type] = df
        else:
            logging.info(f"No data found for issue type: {issue_type}")

    # --- Summary Logging --- #
    has_data = False
    logging.info("\n--- Summary --- ")
    for issue_type, df in all_dataframes.items():
        logging.info(f"Total {issue_type}s found: {len(df)}")
        # Optional: Log head for each type if needed, uncomment below
        # logging.info(f"\n{issue_type} Head:")
        # logging.info("%s", df.head())
        has_data = True

    if not has_data:
        logging.warning("No data found for any specified issue type. No Excel file will be generated.")
        return # Exit if no data

    # --- Excel Export --- #
    if args.output:
        output_dir = args.output
        if not os.path.exists(output_dir):
            os.makedirs(output_dir)
            logging.info(f"Created output directory: {output_dir}")

        now_str = datetime.now().strftime("%Y_%m_%d_%H_%M_%S")
        # Use project key in filename for better identification
        sanitized_project_key = args.project_key.replace(":", "_").replace("/", "_")
        output_path = os.path.join(output_dir, f"sonarqube_issues_{sanitized_project_key}_{now_str}.xlsx")

        try:
            with pd.ExcelWriter(output_path, engine='xlsxwriter') as writer:
                logging.info(f"Writing data to Excel file: {output_path}")
                for issue_type, df in all_dataframes.items():
                    # Use issue_type as sheet name, truncate if too long for Excel limits
                    sheet_name = issue_type[:31]
                    logging.info(f"Writing sheet: '{sheet_name}' with {len(df)} issues...")
                    df.to_excel(writer, sheet_name=sheet_name, index=False)
            logging.info("Excel file saved successfully.")
        except Exception as e:
            logging.error(f"Failed to write Excel file: {e}")
    else:
        logging.info("Output directory not specified. Skipping Excel file generation.")

if __name__ == "__main__":
    main()
