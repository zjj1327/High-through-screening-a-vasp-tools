MODULES = [
    # Structure Processing
    {"code": 101, "name": "Standardize Names", "plugin": "101_standardize_names", "function": "run", "category": "Structure Processing"},
    {"code": 102, "name": "Atom Replace and Renumber", "plugin": "102_atom_replace_renumber", "function": "run", "category": "Structure Processing"},
    {"code": 103, "name": "Vacuum Layer Adjustment", "plugin": "103_vacuum_adjust", "function": "run", "category": "Structure Processing"},
    {"code": 104, "name": "Supercell Expansion", "plugin": "104_supercell_expansion", "function": "run", "category": "Structure Processing"},
    # 修改 104 为带子命令的字典结构
    {
        "code": 105,
        "name": "Expansion & Orthogonalization",
        "category": "Structure Processing",
        "subcommands": [
            {"code": 115, "name": "Hex-to-Ortho Transformation", "plugin": "115_hex_orthogonalize", "function": "run"},
        ],
    },
    # File and Data Extraction
    {
        "code": 201,
        "name": "File and Folder Extraction",
        "category": "File Extraction",
        "subcommands": [
            {"code": 211, "name": "Extract Specific Files", "plugin": "211_file_extractor", "function": "run"},
            {"code": 221, "name": "Extract Matched Folders", "plugin": "221_folder_extractor", "function": "run"},
        ],
    },
    {"code": 202, "name": "Extract Elemental Energies", "plugin": "202_extract_element_energy", "function": "run", "category": "File Extraction"},
    {"code": 203, "name": "Extract Formation Energies", "plugin": "203_extract_formation_energy", "function": "run", "category": "File Extraction"},
    {"code": 204, "name": "Extract Band Gap", "plugin": "204_extract_bandgap", "function": "run", "category": "File Extraction"},
    {   
        "code": 205, 
        "name": "DP Related Parameters",
        "category": "File Extraction", 
        "subcommands": [
            {"code": 215, "name": "Effective Mass Extraction", "plugin": "215_effective mass extraction", "function": "run"},
            {"code": 225, "name": "Extract Deformation Data", "plugin": "225_deformation_extract", "function": "run"},
        ],
    },
    # High-throughput Calculation
    {
        "code": 301,
        "name": "Basic Input Generation",
        "category": "High-throughput Calculation",
        "subcommands": [
            {"code": 311, "name": "Generate POSCAR Folders", "plugin": "311_generate_poscar", "function": "run"},
            {"code": 321, "name": "Band Structure Calculation", "plugin": "321_band_calculation", "function": "run"},
            {"code": 331, "name": "Replace INCAR with INCAR.bak", "plugin": "331_replace_incar", "function": "run"},
            {"code": 341, "name": "Generate KPOINTS", "plugin": "341_generate_kpoints", "function": "run"},
            {"code": 351, "name": "Batch INCAR/KPOINTS/POTCAR", "plugin": "351_generate_incar_kp", "function": "run"},
        ],
    },
    {
        "code": 302,
        "name": "Convergence Check",
        "category": "High-throughput Calculation",
        "subcommands": [
            {"code": 312, "name": "Relaxation Result Check", "plugin": "312_check_relax", "function": "run"},
            {"code": 322, "name": "SCF / Band Convergence Check", "plugin": "322_check_scf_band", "function": "run"},
        ],
    },
    {
        "code": 303,
        "name": "Thermoelectric Calculation",
        "category": "High-throughput Calculation",
        "subcommands": [
            {"code": 313, "name": "Power Factor Calculation", "plugin": "313_power_factor_calc", "function": "run"},
            {"code": 323, "name": "PF Data Processing", "plugin": "323_pf_data_processing", "function": "run"},
        ],
    },
    {"code": 319, "name": "Effective Mass Calculation", "plugin": "319_effective_mass", "function": "run", "category": "High-throughput Calculation"},
    {"code": 329, "name": "Deformation Potential E1 Prep", "plugin": "329_deformation_prep", "function": "run", "category": "High-throughput Calculation"},

    # High-throughput Screen
    {
        "code": 401,
        "name": "Basic Screening",
        "category": "High-throughput Screen",
        "subcommands": [
            {"code": 411, "name": "Formation Energy Screening", "plugin": "411_formation_screen", "function": "run"},
            {"code": 421, "name": "Band Gap Screening", "plugin": "421_bandgap_screen", "function": "run"},
        ],
    },
        {
        "code": 402,
        "name": "Thermoelectric Screening",
        "category": "High-throughput Screen", 
        "subcommands": [
            {"code": 412, "name": "PF/t Screening", "plugin": "412_pf_screen", "function": "run"},
            {"code": 422, "name": "Effective Mass Screening", "plugin": "422_effective_mass_screening", "function": "run"},
        ],
    },
    
    # Job Submission 
    {"code": 501, "name": "Slurm Job Submission", "plugin": "501_slurm_submit", "function": "run", "category": "Job Submission"},
]