"""Test para validar cálculo de acciones sugeridas."""

print("=== Validación de acciones sugeridas ===")

# KGC: 4 acciones a $27.40
kgc_price = 27.40
kgc_suggested = 4
kgc_value = kgc_price * kgc_suggested
print(f"KGC: {kgc_suggested} acciones x ${kgc_price} = ${kgc_value:.2f}")
print(f"  Reporte dice: $109.60")
print(f"  Coincide: {abs(kgc_value - 109.60) < 0.01}")

# BZ: 13 acciones a $17.46
bz_price = 17.46
bz_suggested = 13
bz_value = bz_price * bz_suggested
print(f"\nBZ: {bz_suggested} acciones x ${bz_price} = ${bz_value:.2f}")
print(f"  Reporte dice: $226.98")
print(f"  Coincide: {abs(bz_value - 226.98) < 0.01}")
