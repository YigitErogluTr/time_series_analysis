# app.py
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib.patches import Rectangle
from matplotlib.backends.backend_pdf import PdfPages
from datetime import datetime

# İstatistiksel modeller
from statsmodels.tsa.statespace.sarimax import SARIMAX
from statsmodels.tsa.holtwinters import ExponentialSmoothing

# ML (kuantil)
from sklearn.ensemble import GradientBoostingRegressor
from scipy.stats import norm

# Popup
import tkinter as tk
from tkinter import ttk, messagebox

CSV_PATH = r"C:\Users\user\Desktop\time_series_analysis\data\sales.data.xlsx"

# ---------------------- POPUP FORM ----------------------
def ask_params():
    def on_ok():
        try:
            start = pd.to_datetime(e_start.get().strip())
            end = pd.to_datetime(e_end.get().strip())
            f_end = pd.to_datetime(e_forecast.get().strip())
            a = float(e_alpha.get().strip())
            if not (0 < a < 1):
                raise ValueError("Alpha 0-1 aralığında olmalı")
        except Exception as ex:
            messagebox.showerror("Hata", f"Girdi hatası: {ex}")
            return
        vals["start"], vals["end"], vals["forecast_end"], vals["alpha"] = start, end, f_end, a
        win.destroy()

    root = tk.Tk(); root.withdraw()
    win = tk.Toplevel(); win.title("Zaman Serisi Parametreleri"); win.resizable(False, False)
    frm = ttk.Frame(win, padding=12); frm.grid()

    ttk.Label(frm, text="Gerçek Başlangıç (YYYY-MM-DD)").grid(row=0, column=0, sticky="w", pady=4)
    e_start = ttk.Entry(frm, width=20); e_start.grid(row=0, column=1, padx=8)

    ttk.Label(frm, text="Gerçek Bitiş (YYYY-MM-DD)").grid(row=1, column=0, sticky="w", pady=4)
    e_end = ttk.Entry(frm, width=20); e_end.grid(row=1, column=1, padx=8)

    ttk.Label(frm, text="Tahmin Bitiş (YYYY-MM-DD)").grid(row=2, column=0, sticky="w", pady=4)
    e_forecast = ttk.Entry(frm, width=20); e_forecast.grid(row=2, column=1, padx=8)

    ttk.Label(frm, text="Alpha (örn. 0.05)").grid(row=3, column=0, sticky="w", pady=4)
    e_alpha = ttk.Entry(frm, width=20); e_alpha.grid(row=3, column=1, padx=8)

    today = pd.Timestamp.today().normalize()
    e_start.insert(0, (today - pd.Timedelta(days=365)).strftime("%Y-%m-%d"))
    e_end.insert(0, today.strftime("%Y-%m-%d"))
    e_forecast.insert(0, (today + pd.DateOffset(months=6)).strftime("%Y-%m-%d"))
    e_alpha.insert(0, "0.05")

    ttk.Button(frm, text="Tamam", command=on_ok).grid(row=4, column=0, columnspan=2, pady=10, sticky="ew")
    vals = {}
    win.grab_set(); root.wait_window(win); root.destroy()
    return vals["start"], vals["end"], vals["forecast_end"], vals["alpha"]

# ---------------------- VERİ & ARAÇLAR ----------------------
def load_daily_profit(path: str):
    import os
    ext = os.path.splitext(path)[1].lower()

    # Hem CSV hem Excel'i destekle; Türkçe sayı formatı için decimal=',' kullan
    if ext in [".xlsx", ".xls"]:
        df = pd.read_excel(
            path,
            engine="openpyxl",
            parse_dates=["order_date"],
            decimal=",",          # 8,09 gibi değerleri doğru okur
        )
    else:
        # CSV ise; encoding fallback ve Türkçe ondalık desteği
        try:
            df = pd.read_csv(path, parse_dates=["order_date"], encoding="utf-8", decimal=",")
        except UnicodeDecodeError:
            df = pd.read_csv(path, parse_dates=["order_date"], encoding="cp1254", decimal=",")

    # Kolonları güvenli sayıya çevir
    for col in ["sales_amount"]:
        if col in df.columns:
            # olası binlik ayraçlarını (.) temizle, ondalık virgül zaten decimal=',' ile alınır
            if df[col].dtype == object:
                df[col] = (
                    df[col].astype(str)
                           .str.replace(".", "", regex=False)   # 1.234 → 1234
                           .str.replace(" ", "", regex=False)
                )
            df[col] = pd.to_numeric(df[col], errors="coerce")

    # PROFIT hesaplama: eldeki alanlara göre akıllı seçim
    # 1) sales_amount varsa onu "kazanç/ciro" olarak kullan

    if "doc_totals" in df.columns and df["doc_totals"].notna().any():
        df["profit"] = df["doc_totals"]


    # Günlük toplama
    daily = (
        df.groupby("order_date", as_index=False)["profit"]
          .sum()
          .sort_values("order_date")
    )

    # Eksik günleri 0 ile doldur
    full_idx = pd.date_range(daily["order_date"].min(), daily["order_date"].max(), freq="D")
    y = (
        daily.set_index("order_date")
             .reindex(full_idx)
             .fillna(0.0)
             .rename_axis("order_date")["profit"]
    )
    return y


def month_start_range(after_date: pd.Timestamp, until_date: pd.Timestamp):
    # after_date'ten SONRAKİ ayın 1'i ile başlar
    start = (after_date + pd.offsets.MonthBegin(1)).normalize()
    end = pd.Timestamp(until_date).normalize()
    if start > end:
        return pd.DatetimeIndex([])
    return pd.date_range(start, end, freq="MS")

def format_date_axis(ax):
    ax.xaxis.set_major_locator(mdates.AutoDateLocator())
    ax.xaxis.set_major_formatter(mdates.ConciseDateFormatter(mdates.AutoDateLocator()))

def draw_box_at(ax, x_pos_num, lo, q1, med, q3, hi, box_half=8):
    # box_half gün cinsinden yarı genişlik (MS noktası etrafında kutu)
    rect = Rectangle((x_pos_num - box_half, q1), 2*box_half, q3 - q1, alpha=0.30)
    ax.add_patch(rect)
    ax.hlines(med, x_pos_num - box_half, x_pos_num + box_half, linewidth=1.6, color="black")
    ax.vlines(x_pos_num, lo, hi, linewidth=1.1, color="black")
    ax.hlines([lo, hi], x_pos_num - 3, x_pos_num + 3, linewidth=1.0, color="black")

# ---------------------- MODELLER ----------------------
def forecast_sarima_daily(y_hist, horizon_days, alpha):
    sarimax = SARIMAX(y_hist, order=(1,1,1), seasonal_order=(1,1,1,7),
                      enforce_stationarity=False, enforce_invertibility=False)
    fit = sarimax.fit(disp=False)
    fc = fit.get_forecast(steps=horizon_days)
    mean = fc.predicted_mean
    ci = fc.conf_int(alpha=alpha)  # iki sütun: lower/upper
    lower = ci.iloc[:, 0]
    upper = ci.iloc[:, 1]
    # CI’den sigma yaklaşıkla ve simülasyon üret (SARIMA için q25–q75)
    z = norm.ppf(1 - alpha/2.0)
    sigma = (upper - lower) / (2 * z)
    N = 1000
    sims = np.random.normal(loc=mean.values.reshape(1, -1),
                            scale=sigma.values.reshape(1, -1),
                            size=(N, horizon_days))
    q25 = np.percentile(sims, 25, axis=0)
    q50 = np.percentile(sims, 50, axis=0)
    q75 = np.percentile(sims, 75, axis=0)
    return mean, lower, q25, q50, q75, upper  # günlük seri/ndarray

def forecast_ets_daily(y_hist, horizon_days, alpha):
    model = ExponentialSmoothing(y_hist, trend="add", seasonal="add",
                                 seasonal_periods=7, initialization_method="estimated")
    fit = model.fit(optimized=True)
    point = fit.forecast(horizon_days)
    # residual bootstrap
    fitted = fit.fittedvalues.reindex(y_hist.index)
    resid = (y_hist - fitted).dropna().values
    if len(resid) < 20:
        raise RuntimeError("ETS bootstrap için >=20 gün kalıntı önerilir.")
    N = 1000
    sims = np.zeros((N, horizon_days))
    for i in range(N):
        noise = np.random.choice(resid, size=horizon_days, replace=True)
        sims[i, :] = point.values + noise
    q25 = np.percentile(sims, 25, axis=0)
    q50 = np.percentile(sims, 50, axis=0)
    q75 = np.percentile(sims, 75, axis=0)
    lo  = np.percentile(sims, alpha/2*100, axis=0)
    hi  = np.percentile(sims, (1-alpha/2)*100, axis=0)
    return point, lo, q25, q50, q75, hi  # günlük

def forecast_ml_quantile_daily(y_hist, horizon_days, alpha):
    # Özellikler
    def make_features(series: pd.Series, index: pd.DatetimeIndex):
        df_feat = pd.DataFrame({"y": series.values}, index=index)
        for lag in [1, 7, 14, 28]:
            df_feat[f"lag_{lag}"] = df_feat["y"].shift(lag)
        for win in [7, 14, 28]:
            df_feat[f"roll_mean_{win}"] = df_feat["y"].shift(1).rolling(win).mean()
            df_feat[f"roll_std_{win}"]  = df_feat["y"].shift(1).rolling(win).std()
        dt = df_feat.index
        df_feat["dow"] = dt.dayofweek
        df_feat["dom"] = dt.day
        df_feat["month"] = dt.month
        df_feat["is_wend"] = (df_feat["dow"] >= 5).astype(int)
        df_feat["weekofyear"] = dt.isocalendar().week.astype(int)
        df_feat = df_feat.dropna()
        X = df_feat.drop(columns=["y"])
        y = df_feat["y"]
        return X, y

    X_hist, y_target = make_features(y_hist, y_hist.index)
    if len(X_hist) < 60:
        raise RuntimeError("ML için >=60 gün eğitim önerilir.")

    q_low, q_med, q_high = alpha/2, 0.5, 1 - alpha/2
    q25, q75 = 0.25, 0.75

    def q_model(q):
        return GradientBoostingRegressor(
            loss="quantile", alpha=q,
            n_estimators=500, max_depth=3, learning_rate=0.05, random_state=42
        )

    m_lo  = q_model(q_low).fit(X_hist, y_target)
    m_med = q_model(q_med).fit(X_hist, y_target)
    m_hi  = q_model(q_high).fit(X_hist, y_target)
    m_q25 = q_model(q25).fit(X_hist, y_target)
    m_q75 = q_model(q75).fit(X_hist, y_target)

    def single_row(series: pd.Series, d: pd.Timestamp):
        idx = pd.date_range(series.index.min(), d, freq="D")
        tmp = series.reindex(idx).fillna(0.0)
        X_row, _ = make_features(tmp, tmp.index)
        return X_row.iloc[[-1]]

    y_ext = y_hist.copy()
    lo, med, hi, p25, p75 = [], [], [], [], []
    future_idx = pd.date_range(y_hist.index.max() + pd.Timedelta(days=1), periods=horizon_days, freq="D")
    for d in future_idx:
        Xr = single_row(y_ext, d)
        lo.append(m_lo.predict(Xr)[0])
        med_val = m_med.predict(Xr)[0]
        hi.append(m_hi.predict(Xr)[0])
        p25.append(m_q25.predict(Xr)[0])
        p75.append(m_q75.predict(Xr)[0])
        med.append(med_val)
        y_ext = pd.concat([y_ext, pd.Series([med_val], index=[d])])

    return (pd.Series(lo, index=future_idx),
            pd.Series(p25, index=future_idx),
            pd.Series(med, index=future_idx),
            pd.Series(p75, index=future_idx),
            pd.Series(hi, index=future_idx))

# ---------------------- TABLO + YORUM ----------------------
def make_table(df: pd.DataFrame, ax, title: str, comment: str):
    ax.axis("off")
    ax.set_title(title, pad=8, fontsize=11)
    fmt_df = df.copy()
    for c in fmt_df.columns:
        if c != "Date":
            fmt_df[c] = fmt_df[c].map(lambda x: f"{x:,.0f}" if pd.notna(x) else "")
    tbl = ax.table(cellText=fmt_df.values, colLabels=fmt_df.columns, loc="center")
    tbl.auto_set_font_size(False); tbl.set_fontsize(9); tbl.scale(1, 1.2)
    # Yorum
    ax.text(0.5, -0.25, comment, ha="center", va="top",
            transform=ax.transAxes, fontsize=9, style="italic", wrap=True)

# ---------------------- YORUM ÜRETİCİ ----------------------
def make_comment(model_name: str, df_monthly: pd.DataFrame, y_hist: pd.Series, alpha: float) -> str:
    """
    df_monthly: 'Date','Lower','Q25','Median','Q75','Upper' sütunlu, ay başı (MS) noktaları
    y_hist: günlük tarihsel seri (son 28 gün oynaklık, lag-7 otokorelasyon için)
    """
    # Trend (aylık Median ilk ve son karşılaştırma)
    med = pd.Series(df_monthly["Median"]).dropna()
    if len(med) >= 2 and med.iloc[0] != 0:
        growth = (med.iloc[-1] / med.iloc[0] - 1.0) * 100.0
        if growth > 10:
            trend_txt = f"belirgin ↑ (yaklaşık %{growth:.1f})"
        elif growth < -10:
            trend_txt = f"belirgin ↓ (yaklaşık %{growth:.1f})"
        else:
            trend_txt = f"yatay/sınırlı değişim (≈ %{growth:.1f})"
    else:
        trend_txt = "trend yorumlanamadı (yetersiz/eksik median)"

    # Belirsizlik (IQR / |Median|)
    q25 = pd.Series(df_monthly["Q25"])
    q75 = pd.Series(df_monthly["Q75"])
    iqr = (q75 - q25).abs()
    denom = med.abs().replace(0, np.nan)
    rel_iqr = (iqr / denom).median(skipna=True)
    if pd.isna(rel_iqr):
        unc_txt = "belirsizlik ölçümü sınırlı (veri yetersiz)"
    else:
        if rel_iqr > 0.8:
            unc_txt = "yüksek belirsizlik (IQR/Medyan ≳ 0.8)"
        elif rel_iqr > 0.4:
            unc_txt = "orta belirsizlik (IQR/Medyan ≈ {:.2f})".format(rel_iqr)
        else:
            unc_txt = "düşük/ılımlı belirsizlik (IQR/Medyan ≈ {:.2f})".format(rel_iqr)

    # Haftalık sezonsallık gücü (lag-7 otokorelasyon)
    try:
        ac7 = y_hist.autocorr(lag=7)
    except Exception:
        ac7 = np.nan
    if pd.isna(ac7):
        seas_txt = "haftalık desen tespiti sınırlı"
    else:
        if ac7 >= 0.5:
            seas_txt = f"haftalık desen güçlü (ρ₇ ≈ {ac7:.2f})"
        elif ac7 >= 0.2:
            seas_txt = f"haftalık desen orta (ρ₇ ≈ {ac7:.2f})"
        else:
            seas_txt = f"haftalık desen zayıf (ρ₇ ≈ {ac7:.2f})"

    # Son 28 gün oynaklık (σ/μ)
    if len(y_hist) >= 28:
        last28 = y_hist.iloc[-28:]
        scale = max(last28.mean(), 1e-9)
        vol = last28.std(ddof=1) / scale
        if vol > 1.0:
            vol_txt = f"son 28 günde yüksek relatif oynaklık (σ/μ ≈ {vol:.2f})"
        elif vol > 0.5:
            vol_txt = f"son 28 günde orta relatif oynaklık (σ/μ ≈ {vol:.2f})"
        else:
            vol_txt = f"son 28 günde düşük/ılımlı relatif oynaklık (σ/μ ≈ {vol:.2f})"
    else:
        vol_txt = "son 28 gün oynaklığı için veri yetersiz"

    conf_txt = f"yaklaşık {(1 - alpha) * 100:.0f}% güven düzeyi (bıyıklar Lower–Upper)."

    return (f"{model_name}: Medyan tahminler {trend_txt}. "
            f"Belirsizlik: {unc_txt}. "
            f"Sezonsallık: {seas_txt}. "
            f"{vol_txt}. "
            f"{conf_txt}")

# ---------------------- MAIN ----------------------
if __name__ == "__main__":
    start_actual, end_actual, forecast_end, alpha = ask_params()

    # Veri
    y_all = load_daily_profit(CSV_PATH)
    y_hist = y_all.loc[:end_actual]
    if y_hist.index.min() > start_actual:  # güvenlik
        start_actual = y_hist.index.min()

    last_hist = y_hist.index.max()
    if forecast_end <= last_hist:
        raise ValueError("Tahmin bitiş tarihi, son tarihsel gözlemden sonra olmalı.")

    # Aylık hedef tarihleri (her ayın 1'i)
    ms_targets = month_start_range(last_hist, forecast_end)
    if len(ms_targets) == 0:
        raise ValueError("Verilen aralıkta aybaşı (MS) yok.")
    horizon_days = (forecast_end - last_hist).days

    # --- 1) SARIMA günlük tahmin + yüzdelikler ---
    sar_mean, sar_lo, sar_q25, sar_q50, sar_q75, sar_hi = forecast_sarima_daily(y_hist, horizon_days, alpha)
    sar_idx = pd.date_range(last_hist + pd.Timedelta(days=1), periods=horizon_days, freq="D")
    sar_df = pd.DataFrame({
        "Date": ms_targets,
        "Lower": pd.Series(sar_lo, index=sar_idx).reindex(ms_targets).values,
        "Q25":   pd.Series(sar_q25, index=sar_idx).reindex(ms_targets).values,
        "Median": sar_mean.reindex(ms_targets).values,
        "Q75":   pd.Series(sar_q75, index=sar_idx).reindex(ms_targets).values,
        "Upper": pd.Series(sar_hi, index=sar_idx).reindex(ms_targets).values
    })

    # --- 2) ETS günlük tahmin + bootstrap yüzdelikler ---
    ets_point, ets_lo, ets_q25, ets_q50, ets_q75, ets_hi = forecast_ets_daily(y_hist, horizon_days, alpha)
    ets_idx = pd.date_range(last_hist + pd.Timedelta(days=1), periods=horizon_days, freq="D")
    ets_df = pd.DataFrame({
        "Date": ms_targets,
        "Lower": pd.Series(ets_lo, index=ets_idx).reindex(ms_targets).values,
        "Q25":   pd.Series(ets_q25, index=ets_idx).reindex(ms_targets).values,
        "Median": pd.Series(ets_q50, index=ets_idx).reindex(ms_targets).values,
        "Q75":   pd.Series(ets_q75, index=ets_idx).reindex(ms_targets).values,
        "Upper": pd.Series(ets_hi, index=ets_idx).reindex(ms_targets).values
    })

    # --- 3) ML günlük kuantil tahmin ---
    ml_lo, ml_q25, ml_med, ml_q75, ml_hi = forecast_ml_quantile_daily(y_hist, horizon_days, alpha)
    ml_df = pd.DataFrame({
        "Date": ms_targets,
        "Lower": ml_lo.reindex(ms_targets).values,
        "Q25":   ml_q25.reindex(ms_targets).values,
        "Median": ml_med.reindex(ms_targets).values,
        "Q75":   ml_q75.reindex(ms_targets).values,
        "Upper": ml_hi.reindex(ms_targets).values
    })

    # ---------------------- FIGÜR: 3 yöntem (tek sayfa) ----------------------
    # Günlük gerçek (mavi) + her ayın 1'inde siyah box-plot (Lower, Q25, Median, Q75, Upper)
    fig, axes = plt.subplots(3, 1, figsize=(14, 12), sharex=True)

    def plot_panel(ax, title, table_df):
        # Günlük gerçekler (mavi)
        mask = (y_all.index >= start_actual) & (y_all.index <= end_actual)
        ax.plot(y_all.index[mask], y_all.values[mask], label="Gerçek (Günlük)", linewidth=1.7)

        # Aylık 1'leri kutu olarak çiz (siyah)
        xnums = mdates.date2num(table_df["Date"])
        for xi, lo, q1, med, q3, hi in zip(xnums, table_df["Lower"], table_df["Q25"],
                                           table_df["Median"], table_df["Q75"], table_df["Upper"]):
            if pd.isna(med):  # güvenlik
                continue
            draw_box_at(ax, xi, lo, q1 if not pd.isna(q1) else med,
                        med, q3 if not pd.isna(q3) else med, hi)

        # Medyan noktaları siyah çizgi ile bağla
        ax.plot(table_df["Date"], table_df["Median"], color="black", linewidth=1.5, label="Tahmin (Median)")

        # Son tarihsel gözlem çizgisi
        ax.axvline(last_hist, linestyle="--", linewidth=1.0, color="gray", alpha=0.7)

        ax.set_title(title)
        ax.set_ylabel("Kazanç (Profit)")
        ax.grid(True, alpha=0.35)
        ax.legend()
        format_date_axis(ax)

    plot_panel(axes[0], f"SARIMA — Aylık Tahmin (MS) | Alpha={alpha}", sar_df)
    plot_panel(axes[1], "ETS (Holt-Winters) — Aylık Tahmin (MS)",           ets_df)
    plot_panel(axes[2], "ML (Quantile Gradient Boosting) — Aylık Tahmin (MS)", ml_df)
    axes[-1].set_xlabel("Tarih")
    fig.tight_layout()

    # ---------------------- TABLOLAR: tek sayfa + YORUMLAR ----------------------
    fig_t, axes_t = plt.subplots(3, 1, figsize=(12, 11))
    sar_cmt = make_comment("SARIMA", sar_df, y_hist, alpha)
    ets_cmt = make_comment("ETS (Holt-Winters)", ets_df, y_hist, alpha)
    ml_cmt  = make_comment("ML (Quantile Gradient Boosting)", ml_df, y_hist, alpha)

    make_table(sar_df, axes_t[0], f"SARIMA — Aylık Tahmin (MS) | Alpha={alpha}", sar_cmt)
    make_table(ets_df, axes_t[1], "ETS (Holt-Winters) — Aylık Tahmin (MS)", ets_cmt)
    make_table(ml_df,  axes_t[2], "ML (Quantile GB) — Aylık Tahmin (MS)",  ml_cmt)
    fig_t.tight_layout()

    # ---------------------- PDF & EXCEL KAYIT ----------------------
    with PdfPages("forecast_report.pdf") as pdf:
        pdf.savefig(fig)   # sayfa 1: figürler
        pdf.savefig(fig_t) # sayfa 2: tablolar + yorumlar

    out_xlsx = "monthly_forecast_tables.xlsx"
    with pd.ExcelWriter(out_xlsx, engine="xlsxwriter") as writer:
        sar_df.to_excel(writer, index=False, sheet_name="SARIMA")
        ets_df.to_excel(writer, index=False, sheet_name="ETS")
        ml_df.to_excel(writer, index=False, sheet_name="ML")

    plt.show()

    print("\n✓ Rapor kaydedildi: forecast_report.pdf")
    print(f"✓ Tablolar kaydedildi: {out_xlsx}")
    print(f"Gerçek veri: {start_actual.date()} → {end_actual.date()} | Tahmin MS aralığı: {ms_targets.min().date()} → {ms_targets.max().date()}")
