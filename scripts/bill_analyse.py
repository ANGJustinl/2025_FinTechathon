"""
账单分析工具 - 提供支付宝和微信账单的读取、合并、分析和报告生成.
@author: ANGJustinl 25.11.04
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal, Optional

import pandas as pd
from loguru import logger

# 配置 loguru
logger.remove()  # 移除默认处理器
logger.add(
    lambda msg: print(msg, end=""),
    format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>",
    level="INFO"
)


@dataclass
class BillConfig:
    """账单处理配置类"""
    
    # 标准列名
    REQUIRED_COLUMNS: list[str] = field(default_factory=lambda: [
        '交易订单号', '交易分类', '交易对方', '对方账号', 
        '商品说明', '收/支', '金额', '收/付款方式', 
        '交易状态', '备注', '交易时间'
    ])
    
    # 支付宝配置
    alipay_skiprows: int = 24
    alipay_encoding: str = 'GBK'
    
    # 微信配置
    wechat_skiprows: int = 16
    wechat_column_map: dict[str, str] = field(default_factory=lambda: {
        '交易单号': '交易订单号',
        '交易类型': '交易分类',
        '商品': '商品说明',
        '金额(元)': '金额',
        '支付方式': '收/付款方式',
        '当前状态': '交易状态'
    })
    
    # 过滤配置
    exclude_income_expense: list[str] = field(default_factory=lambda: ['不计收支', '/'])


class BillReader:
    """账单读取器基类"""
    
    def __init__(self, config: BillConfig):
        self.config = config
    
    def read_alipay(self, file_path: Path | str) -> pd.DataFrame:
        """
        读取支付宝账单
        
        Args:
            file_path: 支付宝账单文件路径
            
        Returns:
            标准化后的 DataFrame
            
        Raises:
            FileNotFoundError: 文件不存在
            ValueError: 文件格式不正确
        """
        try:
            df = pd.read_csv(
                file_path,
                skiprows=self.config.alipay_skiprows,
                encoding=self.config.alipay_encoding
            )
            
            # 验证必需列
            missing_cols = set(self.config.REQUIRED_COLUMNS) - set(df.columns)
            if missing_cols:
                raise ValueError(f"支付宝账单缺少必需列: {missing_cols}")
            
            # 选择需要的列并添加来源标识
            result = df[self.config.REQUIRED_COLUMNS].copy()
            result['分类'] = '支付宝'
            
            logger.info(f"成功读取支付宝账单: {len(result)} 条记录")
            return result
            
        except FileNotFoundError:
            logger.error(f"支付宝账单文件不存在: {file_path}")
            raise
        except Exception as e:
            logger.error(f"读取支付宝账单失败: {e}")
            raise
    
    def read_wechat(self, file_path: Path | str) -> pd.DataFrame:
        """
        读取微信账单
        
        Args:
            file_path: 微信账单文件路径
            
        Returns:
            标准化后的 DataFrame
            
        Raises:
            FileNotFoundError: 文件不存在
            ValueError: 文件格式不正确
        """
        try:
            df = pd.read_csv(
                file_path,
                skiprows=self.config.wechat_skiprows
            )
            
            # 重命名列
            df = df.rename(columns=self.config.wechat_column_map)
            
            # 创建标准化 DataFrame
            result = pd.DataFrame(columns=self.config.REQUIRED_COLUMNS)
            
            # 复制存在的列
            for col in self.config.REQUIRED_COLUMNS:
                if col in df.columns:
                    result[col] = df[col]
                else:
                    result[col] = "/"
            
            # 清理金额列（去除货币符号和千分位）
            result['金额'] = (
                result['金额']
                .astype(str)
                .str.replace(r'[¥￥,]', '', regex=True)
                .astype(float)
            )
            
            # 添加来源标识
            result['分类'] = '微信'
            
            logger.info(f"成功读取微信账单: {len(result)} 条记录")
            return result
            
        except FileNotFoundError:
            logger.error(f"微信账单文件不存在: {file_path}")
            raise
        except Exception as e:
            logger.error(f"读取微信账单失败: {e}")
            raise


class BillProcessor:
    """账单处理器"""
    
    def __init__(self, config: BillConfig):
        self.config = config
        self.reader = BillReader(config)
    
    def merge_bills(
        self,
        alipay_path: Path | str,
        wechat_path: Path | str,
        output_path: Path | str
    ) -> pd.DataFrame:
        """
        合并支付宝和微信账单
        
        Args:
            alipay_path: 支付宝账单路径
            wechat_path: 微信账单路径
            output_path: 输出文件路径
            
        Returns:
            合并后的 DataFrame
        """
        # 读取两个账单
        alipay_df = self.reader.read_alipay(alipay_path)
        wechat_df = self.reader.read_wechat(wechat_path)
        
        # 过滤无效记录
        alipay_df = self._filter_invalid_records(alipay_df)
        wechat_df = self._filter_invalid_records(wechat_df)
        
        # 合并
        merged_df = pd.concat([alipay_df, wechat_df], ignore_index=True)
        
        # 保存
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        merged_df.to_csv(output_path, index=False, encoding='utf-8-sig')
        
        logger.info(f"成功合并账单，共 {len(merged_df)} 条记录，已保存至 {output_path}")
        return merged_df
    
    def _filter_invalid_records(self, df: pd.DataFrame) -> pd.DataFrame:
        """过滤无效的收支记录"""
        return df[~df['收/支'].isin(self.config.exclude_income_expense)].copy()


class BillAnalyzer:
    """账单分析器"""
    
    def __init__(self, data: pd.DataFrame):
        self.data = self._prepare_data(data)
    
    def _prepare_data(self, data: pd.DataFrame) -> pd.DataFrame:
        """准备数据：清理和标准化"""
        df = data.copy()
        
        # 确保金额是数值型
        if df['金额'].dtype == object:
            df['金额'] = (
                df['金额']
                .astype(str)
                .str.replace(r'[¥￥,]', '', regex=True)
                .astype(float)
            )
        
        return df
    
    def get_summary(self) -> dict[str, float]:
        """获取账单摘要统计"""
        expense_df = self.data[self.data['收/支'] == '支出']
        income_df = self.data[self.data['收/支'] == '收入']
        
        total_expense = expense_df['金额'].sum()
        total_income = income_df['金额'].sum()
        balance = total_income - total_expense
        
        return {
            'total_expense': total_expense,
            'total_income': total_income,
            'balance': balance,
            'expense_count': len(expense_df),
            'income_count': len(income_df)
        }
    
    def analyze_by_category(
        self,
        transaction_type: Literal['支出', '收入']
    ) -> pd.Series:
        """按交易分类统计"""
        filtered_data = self.data[self.data['收/支'] == transaction_type]
        return (
            filtered_data
            .groupby('交易分类')['金额']
            .sum()
            .sort_values(ascending=False)
        )
    
    def get_category_details(
        self,
        transaction_type: Literal['支出', '收入'],
        category: str
    ) -> pd.DataFrame:
        """获取特定分类的详细记录"""
        return self.data[
            (self.data['收/支'] == transaction_type) &
            (self.data['交易分类'] == category)
        ].copy()


class MarkdownReportGenerator:
    """Markdown 报告生成器"""
    
    def __init__(self, analyzer: BillAnalyzer):
        self.analyzer = analyzer
    
    def generate_report(self, output_path: Path | str) -> None:
        """
        生成完整的 Markdown 报告
        
        Args:
            output_path: 输出文件路径
        """
        content_parts = [
            self._generate_summary_section(),
            self._generate_expense_analysis(),
            self._generate_income_analysis(),
            self._generate_details_section()
        ]
        
        content = '\n\n'.join(content_parts)
        
        # 保存文件
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(content, encoding='utf-8')
        
        logger.info(f"Markdown 报告已生成: {output_path}")
    
    def _generate_summary_section(self) -> str:
        """生成摘要部分"""
        summary = self.analyzer.get_summary()
        
        return (
            f"# 📊 账单分析报告\n\n"
            f"**本月消费总额**：￥{summary['total_expense']:.2f}  |  "
            f"**本月收入总额**：￥{summary['total_income']:.2f}  |  "
            f"**本月结余**：￥{summary['balance']:.2f}\n\n"
            f"**交易笔数**：消费 {summary['expense_count']} 笔，收入 {summary['income_count']} 笔"
        )
    
    def _generate_expense_analysis(self) -> str:
        """生成支出分析部分"""
        expense_by_category = self.analyzer.analyze_by_category('支出')
        
        content = ["## 消费类型分析 💸\n"]
        content.append("以下是各消费交易分类与消费金额：\n")
        content.append("| 交易分类 | 消费金额 | 占比 |")
        content.append("| -------- | -------- | ---- |")
        
        total_expense = expense_by_category.sum()
        for category, amount in expense_by_category.items():
            percentage = (amount / total_expense * 100) if total_expense > 0 else 0
            content.append(f"| {category} | ￥{amount:.2f} | {percentage:.1f}% |")
        
        # 详细记录
        content.append("\n### 每个交易分类的详细记录：")
        for category in expense_by_category.index:
            content.append(f"\n#### {category}消费记录 💳")
            details = self.analyzer.get_category_details('支出', category)
            content.append("| 交易对方 | 金额 | 分类 | 交易时间 |")
            content.append("| -------- | ---- | ---- | -------- |")
            
            for _, row in details.iterrows():
                content.append(
                    f"| {row['交易对方']} | ￥{row['金额']:.2f} | "
                    f"{row['分类']} | {row['交易时间']} |"
                )
        
        return '\n'.join(content)
    
    def _generate_income_analysis(self) -> str:
        """生成收入分析部分"""
        income_by_category = self.analyzer.analyze_by_category('收入')
        
        content = ["## 收入类型分析 💵\n"]
        content.append("以下是各收入交易分类与收入金额：\n")
        content.append("| 交易分类 | 收入金额 | 占比 |")
        content.append("| -------- | -------- | ---- |")
        
        total_income = income_by_category.sum()
        for category, amount in income_by_category.items():
            percentage = (amount / total_income * 100) if total_income > 0 else 0
            content.append(f"| {category} | ￥{amount:.2f} | {percentage:.1f}% |")
        
        # 详细记录
        content.append("\n### 每个交易分类的详细记录：")
        for category in income_by_category.index:
            content.append(f"\n#### {category}收入记录 💼")
            details = self.analyzer.get_category_details('收入', category)
            content.append("| 交易对方 | 金额 | 分类 | 交易时间 |")
            content.append("| -------- | ---- | ---- | -------- |")
            
            for _, row in details.iterrows():
                content.append(
                    f"| {row['交易对方']} | ￥{row['金额']:.2f} | "
                    f"{row['分类']} | {row['交易时间']} |"
                )
        
        return '\n'.join(content)
    
    def _generate_details_section(self) -> str:
        """生成收支明细部分"""
        data_sorted = self.analyzer.data.sort_values(by='交易时间')
        
        content = ["## 收支明细\n"]
        content.append(
            "| 交易分类 | 分类 | 收/支 | 金额 | 交易对方 | "
            "商品说明 | 对方账号 | 收/付款方式 | 交易状态 | 备注 | 交易时间 |"
        )
        content.append(
            "| -------- | ---- | ----- | ---- | -------- | "
            "-------- | -------- | ------------ | -------- | ---- | -------- |"
        )
        
        for _, row in data_sorted.iterrows():
            content.append(
                f"| {row['交易分类']} | {row['分类']} | {row['收/支']} | "
                f"￥{row['金额']:.2f} | {row['交易对方']} | {row['商品说明']} | "
                f"{row['对方账号']} | {row['收/付款方式']} | {row['交易状态']} | "
                f"{row['备注']} | {row['交易时间']} |"
            )
        
        return '\n'.join(content)


def main():
    """主函数：执行账单分析流程"""
    # 配置
    config = BillConfig()
    
    # 文件路径
    alipay_path = Path('./scripts/alipay.csv')
    wechat_path = Path('./scripts/wechat.csv')
    merged_path = Path('./scripts/合并账单.csv')
    report_path = Path('./scripts/账单分析报告.md')
    
    try:
        # 1. 合并账单
        processor = BillProcessor(config)
        merged_data = processor.merge_bills(alipay_path, wechat_path, merged_path)
        
        # 2. 分析数据
        analyzer = BillAnalyzer(merged_data)
        summary = analyzer.get_summary()
        
        logger.info("账单摘要:")
        logger.info(f"  总支出: ￥{summary['total_expense']:.2f}")
        logger.info(f"  总收入: ￥{summary['total_income']:.2f}")
        logger.info(f"  结余: ￥{summary['balance']:.2f}")
        
        # 3. 生成报告
        report_generator = MarkdownReportGenerator(analyzer)
        report_generator.generate_report(report_path)
        
        logger.info("✅ 账单分析完成！")
        
    except Exception as e:
        logger.error(f"❌ 账单分析失败: {e}")
        raise


if __name__ == '__main__':
    main()