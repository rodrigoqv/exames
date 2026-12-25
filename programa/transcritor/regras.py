"""Tabela de exames: sigla, como o nome aparece nos laudos e tipo de resultado.

Para incluir um exame novo, acrescente uma linha em EXAMES.
- sigla: como vai aparecer no prontuário
- padrao: expressão regular aplicada ao INÍCIO da linha, em minúsculas e
  sem acentos (ex.: "acido urico" casa com "ÁCIDO ÚRICO")
- tipo: "num" (número), "qual" (reagente / não reagente), "pct" (aceita %)
- milhar: True se o número costuma vir com ponto de milhar (6.030 → 6030)

A ordem da lista ORDEM é a ordem de saída na linha do prontuário.
Exames que não estão em ORDEM vão para o fim da linha.
"""

EXAMES = [
    # sigla, padrão (início da linha), tipo, milhar
    ("HbA1c", r"(hemoglobina glicada|hemoglobina glicosilada|hba1c|a1c\b)", "pct", False),
    ("Hb", r"hemoglobina\b(?!\s*(glicada|glicosilada|corpuscular|media|a1c|-\s*hba1c))", "num", False),
    ("Leuc", r"(leucocitos|leucometria)(?!\s*(tipicos|ativados|esterase))", "num", True),
    ("PQT", r"(contagem de )?plaquetas\b", "num", True),
    ("VHs", r"(velocidade de )?hemossedimentacao|v\.?h\.?s\.?\b", "num", False),
    ("PCR", r"(pcr\b(?!\s*para)|proteina c reativa)", "num", False),
    ("U", r"ureia\b", "num", False),
    ("Cr", r"creatinina\b(?!\s*(urinaria|na urina|em urina|quinase|fosfoquinase|clearance))", "num", False),
    ("Creatina", r"creatina\b(?!\s*(quinase|fosfoquinase|kinase))", "num", False),
    ("TFG", r"(\*?\s*egfr|taxa de filtracao|ritmo de filtracao|tfg\b|filtracao glomerular)", "num", False),
    ("Na", r"sodio\b", "num", False),
    ("K", r"potassio\b", "num", False),
    ("Cai", r"calcio ion", "num", False),
    ("Ca", r"calcio\b(\s*total|\s*serico)?(?!\s*ion)", "num", False),
    ("P", r"fosforo\b", "num", False),
    ("Mg", r"magnesio\b", "num", False),
    ("AU", r"acido urico\b", "num", False),
    ("Vit D", r"(25.?hidroxi|vitamina d\b)", "num", False),
    ("PTH", r"(pth\b|paratormonio|hormonio da paratireoide)", "num", False),
    ("G", r"(glicose|glicemia)\b(?!\s*(media|estimada))", "num", False),
    ("TGL", r"triglicer", "num", False),
    ("CT", r"colesterol total\b", "num", False),
    ("n-HDL", r"(nao.?-?\s*hdl|colesterol nao.?-?\s*hdl)", "num", False),
    ("VLDL", r"(vldl|colesterol vldl)", "num", False),
    ("LDL", r"(ldl|colesterol ldl)", "num", False),
    ("HDL", r"(hdl|colesterol hdl)", "num", False),
    ("Castelli I", r"ind.ce de castelli i\b", "num", False),
    ("Castelli II", r"ind.ce de castelli ii\b", "num", False),
    ("TGO", r"(tgo\b|ast\b|transaminase oxal|aspartato amino)", "num", False),
    ("TGP", r"(tgp\b|alt\b|transaminase piru|alanina amino)", "num", False),
    ("GGT", r"(gama.?glutamil|ggt\b|gama gt\b)", "num", False),
    ("FA", r"fosfatase alcalina", "num", False),
    ("BT", r"bilirrubina total", "num", False),
    ("Alb", r"albumina\b(?!\s*(percentual|%))", "num", False),
    ("CPK", r"(cpk\b|creatinofosfoquinase|creatina quinase|creatinoquinase|ck total|ck\b)", "num", False),
    ("TSH", r"(tsh\b|hormonio tireoestimulante|hormonio tireo-?estimulante)", "num", False),
    ("T4L", r"(t4 livre|tiroxina livre|t4l\b|t4 - tiroxina livre)", "num", False),
    ("Ferritina", r"ferritina", "num", False),
    ("Fe", r"ferro\b(\s*serico)?(?!\s*(capacidade|ligacao))", "num", False),
    ("B12", r"(vitamina b.?12|b12\b|cobalamina)", "num", False),
    ("FR", r"fator reumat", "num", False),
    ("Anti-CCP", r"(anti.?ccp|anticorpos? anti.?peptideo citrulinado)", "num", False),
    ("Anti-DNA", r"(anti.?dna|anticorpos? anti.?dna)", "qual", False),
    ("Anti-Sm", r"anti.?sm\b", "num", False),
    ("Anti-RNP", r"anti.?(u1.?)?rnp", "num", False),
    ("Anti-Ro", r"(anti.?ss.?a\b|anti.?ro\b|ssa\s*/\s*ro)", "num", False),
    ("Anti-La", r"(anti.?ss.?b\b|anti.?la\b|ssb\s*/\s*la)", "num", False),
    ("C3", r"(complemento )?c3\b", "num", False),
    ("C4", r"(complemento )?c4\b", "num", False),
    ("ANCA", r"(anca\b|anticorpos? anti.?citoplasma de neutrofilo)", "qual", False),
    ("HBsAg", r"(hbsag|hepatite b\s*-?\s*hbsag)", "qual", False),
    ("Anti-HBs", r"(anti.?hbs\b|hepatite b\s*-\s*anticorpo de superficie|anticorpo contra antigeno de superficie)", "num", False),
    ("Anti-HBc IgM", r"(anti.?hbc igm|anticorpos anti.?hbc igm)", "qual", False),
    ("Anti-HBc", r"(anti.?hbc|hepatite b\s*-\s*anti hbc)", "qual", False),
    ("Anti-HCV", r"(anti.?hcv|hepatite c\b)", "qual", False),
    ("Anti-HIV", r"(anti.?hiv|hiv\b)", "qual", False),
    ("VDRL", r"vdrl", "qual", False),
    ("Sífilis", r"(sifilis|sorologia para sifilis|anticorpos? anti.?t\.?\s*pallidum)", "qual", False),
    ("Prot 24h", r"proteinuria (de )?24", "num", False),
    ("RPC", r"relacao proteina.?/?\s*creatinina", "num", False),
    # Exames que não estão na lista principal (vão para o fim da linha)
    ("Anti-TPO", r"(anti.?tpo|anticorpos? anti.?tiroperoxidase|anticorpos? anti.?peroxidase)", "num", False),
    ("Apo B", r"apolipoproteina b", "num", False),
    ("Amilase", r"amilase", "num", False),
    ("Lipase", r"lipase", "num", False),
    ("E2", r"estradiol", "num", False),
    ("FSH", r"(fsh\b|hormonio foliculo)", "num", False),
    ("LH", r"(lh\b|hormonio luteinizante)", "num", False),
    ("SHBG", r"shbg", "num", False),
    ("PSA L", r"(psa livre|antigeno prostatico especifico\s*-?\s*psa livre)", "num", False),
    ("PSA T", r"(psa total|psa\b|antigeno prostatico especifico)", "num", False),
    ("Cu", r"cobre\b", "num", False),
    ("Zn", r"zinco\b", "num", False),
    ("Retic", r"reticulocitos", "pct", False),
    ("Anti-tTG IgA", r"anti.?transglutaminase", "num", False),
    ("IgE", r"(imunoglobulina e\b|ige total)", "num", False),
    ("Anti-gliadina IgG", r"anti.?gliadina igg", "num", False),
    ("Anti-gliadina IgA", r"anti.?gliadina iga", "num", False),
    ("Anti-endomísio", r"anti.?endomisio", "qual", False),
    ("SOF", r"(sangue oculto|pesquisa de sangue oculto)", "qual", False),
    ("HLA-B27", r"hla.?b.?27", "qual", False),
]

ORDEM = [
    "Hb", "Leuc", "PQT", "VHs", "PCR", "U", "Cr", "TFG", "Na", "K", "Ca", "P", "Mg",
    "AU", "Vit D", "PTH", "G", "HbA1c", "TGL", "CT", "HDL", "n-HDL", "LDL", "VLDL",
    "TGO", "TGP", "GGT", "FA", "BT", "Alb", "CPK", "TSH", "T4L", "Ferritina", "Fe", "B12",
    "FR", "Anti-CCP", "FAN", "Anti-DNA", "Anti-Sm", "Anti-RNP", "Anti-Ro", "Anti-La",
    "C3", "C4", "ANCA", "HBsAg", "Anti-HBs", "Anti-HBc", "Anti-HCV", "Anti-HIV", "VDRL",
    "EAS", "Prot 24h", "RPC",
]

# Siglas que não estão na lista principal: o programa avisa quando usa
SIGLAS_EXTRAS = {s for s, *_ in EXAMES} - set(ORDEM)

# Laudos de imagem: palavra do título -> sigla da modalidade
MODALIDADES = [
    (r"(ultrassonografia|ultra-?sonografia|ultrassom|ecografia|usg\b|us\b)", "USG"),
    (r"ressonancia", "RM"),
    (r"(tomografia|angiotomografia)", "TC"),
    (r"(radiografia|raio.?x|rx\b)", "RX"),
    (r"densitometria", "DMO"),
    (r"ecocardiograma", "ECO"),
    (r"eletroneuromiografia", "ENMG"),
    (r"(monitorizacao ambulatorial da pressao|m\.?a\.?p\.?a\b)", "MAPA"),
    (r"eletrocardiograma", "ECG"),
]
