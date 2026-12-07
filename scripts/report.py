"""Human-readable Markdown and JSON reports."""
import json
from datetime import datetime


SCENE_NAMES = {"sunset": "日落", "sunrise": "日出", "soft-light": "阴天柔光", "clear-view": "通透远景"}


def formatted(value, suffix=""):
    return "—" if value is None else f"{value}{suffix}"


def period(item):
    start, end = (datetime.fromisoformat(item[key]) for key in ("start", "end"))
    return f"{start:%H:%M}–{end:%H:%M}"


def render_report(report: dict) -> str:
    lines = [f"# {report['location']} · {SCENE_NAMES[report['scene']]}拍摄", ""]
    recommendations = report["recommendations"]
    primary = (recommendations or report["candidates"] or [None])[0]
    if report["status"] == "unsafe":
        lines.append(f"**不宜出行。** {report['official_warning'] or '预报出现强降水、强阵风或雷暴信号。'}")
    elif report["solar_event_elapsed"]:
        lines.append("**拍摄时段回顾。**")
    if recommendations and report["status"] != "unsafe":
        best = recommendations[0]
        confidence = " · 低置信度" if best["confidence"] == "low" else ""
        lines.append(f"**出行总分 {best['total']}/100** · {period(best)} · "
                     f"模型范围 {best['range'][0]}–{best['range'][1]}{confidence}")
        if len(recommendations) > 1:
            backup = recommendations[1]
            lines.append(f"- 备选时段 {period(backup)}，{backup['total']}/100")
    elif report["status"] == "insufficient_data":
        lines.append("**广域或现场数据不足，无法给出出行总分。**")
    elif report["status"] == "no_window":
        lines.append("**所选日期或时间范围内没有可评估的拍摄时段。**")

    lines += ["", f"{report['date']} · {report['timezone']} · "
              f"{report['latitude']:.4f}, {report['longitude']:.4f}",
              f"报告时间 {report['retrieved_at']}",
              f"数据来源 {'Open-Meteo 历史预报' if report['historical'] else 'Open-Meteo 预报'}",
              ""]
    solar = report["solar"]
    for label, key in (("日出", "sunrise"), ("日落", "sunset"),
                       ("民用曙光", "civil_dawn"), ("民用暮光结束", "civil_dusk")):
        value = solar.get(key)
        if value:
            lines.append(f"- {label} {datetime.fromisoformat(value):%H:%M}")
    if report["bearing"] is not None:
        lines.append(f"- 取样中心方向 {report['bearing']:.1f}°（真北顺时针）")
    if report["sampling"]:
        lines.append(f"- 广域取样至 {max(p['distance_km'] for p in report['sampling'])} 公里")

    lines += ["", "## 各模型的拍摄条件", ""]
    if primary:
        for model, score in primary["models"].items():
            result = report["models"][model]
            lines.append(f"- **{model}** · 总分 {formatted(score['total'])} · "
                         f"场景 {formatted(score['scene_score'])} · 现场 {formatted(score['site_score'])}")
            if score.get("disk_visibility") is not None:
                lines.append(f"  - 圆盘 {score['disk_visibility']} · 霞光 {score['twilight_color']}")
            for reason in score["reasons"]:
                lines.append(f"  - {reason}")
            for band, limits in score.get("low_cloud_by_distance", {}).items():
                lines.append(f"  - {band} 公里低云 {limits[0]}–{limits[1]}%")
            if report["scene"] in {"sunrise", "sunset"}:
                for sample in result["area_samples"]:
                    if sample["point"]["offset"] == 0 and sample["point"]["distance_km"] == 100:
                        items = [f"{stamp[11:16]} {row['cloud_cover_low']:g}%"
                                 for stamp, row in sample["hourly"].items()
                                 if row.get("cloud_cover_low") is not None]
                        if items:
                            lines.append("  - 中心方向 100 公里逐小时低云 " + "、".join(items))
                        break
            local = score["site_averages"]
            if local:
                lines.append(f"  - 降水概率 {formatted(local['precip_probability_pct'], '%')} · "
                             f"降水量 {formatted(local['precipitation_mm'], ' mm')} · "
                             f"风速 {formatted(local['wind_kmh'], ' km/h')} · "
                             f"阵风 {formatted(local['gust_kmh'], ' km/h')} · "
                             f"能见度 {formatted(local['visibility_km'], ' km')}")
            lines.append(f"  - {result['unique_area_grids']} 个独立广域网格 · "
                         f"取数 {result['retrieved_at'] or '未知'}")
            if result["missing_area_fields"]:
                lines.append("  - 广域字段缺失 {}".format("、".join(result["missing_area_fields"])))
            if score["hard_risk"]:
                lines.append("  - 预报出现危险天气信号")
    for model, result in report["models"].items():
        if result.get("error"):
            lines.append(f"- **{model}** · {result['error']}")
    lines += ["", "评分为经验指标。近地平线遮挡还受云底、云厚、地形和折射影响。"
              "临近拍摄时可结合卫星云图与现场观测。"]
    return "\n".join(lines)


def write_json(report: dict, path):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2, allow_nan=False)
