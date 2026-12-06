"""Human-readable Markdown report rendering."""
import json


def render_report(report: dict) -> str:
    lines = [
        f"# 摄影气象报告：{report['location']}",
        "",
        f"- 日期：{report['date']}",
        f"- 坐标：{report['latitude']:.4f}, {report['longitude']:.4f}",
        f"- 时区：{report['timezone']}",
        f"- 数据获取时间：{report['retrieved_at']}",
        "",
        "## 日出日落与太阳位置",
        f"- 日出：{report['solar']['sunrise']}",
        f"- 日落：{report['solar']['sunset']}",
        f"- 民用曙光：{report['solar']['civil_dawn']}",
        f"- 民用暮光结束：{report['solar']['civil_dusk']}",
        f"- 日落前 30 分钟太阳方位角：{report['solar']['sunset_azimuth']:.1f}°（正北 0°，顺时针）",
        "",
        "## 模型分析",
    ]
    for model, result in report["models"].items():
        if result.get("error"):
            lines.append(f"- **{model}**：获取失败：{result['error']}")
            continue
        score = result["score"]
        a = score.get("averages", {})
        lines.append(
            f"- **{model}**：晚霞潜力 {score['sunset_potential']}/100；"
            f"拍摄适宜度 {score['shooting_suitability']}/100；"
            f"低/中/高云 {a.get('cloud_low_pct')}% / {a.get('cloud_mid_pct')}% / "
            f"{a.get('cloud_high_pct')}%；降水概率 {a.get('precip_probability_pct')}%；"
            f"风速/阵风 {a.get('wind_kmh')} / {a.get('gust_kmh')} km/h；"
            f"能见度 {a.get('visibility_km')} km"
        )
        if score.get("hard_risk"):
            lines.append("  - **风险提示：** 触发强降水/高降水概率/强阵风规则，请优先考虑安全。")
    lines += ["", "## 多模型一致性"]
    for metric, data in report["comparison"].items():
        lines.append(
            f"- {metric}：均值 {data['mean']}，范围 {data['range']}，"
            f"标准差 {data['spread']}，有效模型数 {data['models_available']}"
        )
    lines += [
        "",
        "## 日落窗口逐小时数据",
        "| 时间 | 低云 | 中云 | 高云 | 降水概率 | 降水量 mm | 风 km/h | 阵风 km/h | 能见度 km |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in report.get("hourly_window", []):
        def val(k, scale=1):
            v = row.get(k)
            return "—" if v is None else f"{float(v) / scale:.1f}"
        lines.append(
            f"| {row['time']} | {val('cloud_cover_low')} | {val('cloud_cover_mid')} | "
            f"{val('cloud_cover_high')} | {val('precipitation_probability')} | "
            f"{val('precipitation')} | {val('wind_speed_10m')} | "
            f"{val('wind_gusts_10m')} | {val('visibility', 1000)} |"
        )
    lines += [
        "",
        "## 解读边界",
        "- 分数是 v0.1 经验启发式，不是晚霞发生概率，也未经本地历史数据校准。",
        "- 点预报不能判断西侧地平线是否被云墙遮挡；建议临近拍摄时查看卫星云图和现场天空。",
        "- 模型分歧越大，不确定性越高；模型缺失不代表天气变量为零。",
        "- 数据来源：Open-Meteo Forecast API。请遵守其当前使用条款及署名要求。",
    ]
    return "\n".join(lines)


def write_json(report: dict, path):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
