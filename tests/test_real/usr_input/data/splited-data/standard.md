# 🛠 Dataset Schema: Spectral Data Specifications

This document defines the structural and semantic rules for processing raw `.csv` files within the `usr_input/data/splited-data/` directory.

## 1. File Type Definitions
Files are categorized by two primary physical measurement types:
- **`abs` (UV-Vis Absorption Spectra)**: Represents the absorbance intensity across ultraviolet and visible wavelengths.
- **`fi` (Fluorescence Intensity)**: Represents fluorescence emission spectra. 
    - *Standard Conditions:* Excitation wavelength ($\lambda_{ex}$) = **365nm**, Slit width (Excitation/Emission) = **5nm**.

---

## 2. General Data Format
All files follow a comma-separated, row-major format **without column headers** in the raw file:
- **Column 1**: `wavelength_nm` (Integer/Float).
- **Columns 2 to N**: Intensity values corresponding to experimental gradients (Concentration or Ratio).

---

## 3. Metadata Mapping Tables
The interpretation of Columns 2 through 11 is strictly determined by the file name suffix.

### A. Suffix: `*conc.csv` (Concentration Gradient)
These files contain data for single dyes or mixtures across a decreasing concentration gradient.
- **Unit**: mg/mL

| Column Index | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Variable** | Wavelength | **0.05** | **0.045** | **0.04** | **0.035** | **0.03** | **0.025** | **0.02** | **0.015** | **0.01** | **0.005** |

### B. Suffix: `*ratio.csv` (Mixing Ratio Gradient)
These files contain binary mixture data where the relative ratio of the components is varied.
- **Unit**: Dimensionless (Fraction)

| Column Index | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Variable** | Wavelength | **0.9** | **0.8** | **0.7** | **0.6** | **0.5** | **0.4** | **0.3** | **0.2** | **0.1** |

---

## 4. Parser Implementation Directives

> [!CAUTION]
> The Architect Agent must adhere to the following logic to prevent data misalignment:

1. **Headerless Loading**: Use `pandas.read_csv(file, header=None)` since numerical data starts at row 0.
2. **Indexing**: Set the first column as the index (`wavelength`) to facilitate spectral alignment across different files.
3. **Wavelength Harmonization**: If wavelength steps vary between files (e.g., 1nm vs 0.5nm increments), use linear interpolation (`scipy.interpolate.interp1d`) to map all spectra to a unified grid before CIE 1931 integration.
4. **Spectral Slicing**: For colorimetric calculations, slice the wavelength range to **380nm – 780nm**.
5. **Logic Example**:
   ```python
   # Mapping for *conc.csv
   conc_values = [0.05, 0.045, 0.04, 0.035, 0.03, 0.025, 0.02, 0.015, 0.01, 0.005]
   df.columns = ['wavelength'] + [str(c) for c in conc_values]
   ```

---

## 5. Known Data Anomalies

| File Path | Anomaly Description | Impact |
| :--- | :--- | :--- |
| `fi/rhodamine_b-conc.csv` | **Missing Concentration Column**: The column corresponding to concentration **0.04** (expected as the 4th data column / 5th total column) is absent. The file contains only 10 columns total. | Parsers must skip the `0.04` concentration when mapping this specific file to prevent index misalignment for lower concentrations. |
