import { useState } from "react";
import {
  LineChart, Line, BarChart, Bar, ComposedChart,
  XAxis, YAxis, CartesianGrid, Tooltip, Legend,
  ReferenceLine, ResponsiveContainer, Area, AreaChart
} from "recharts";

// ── DATA ────────────────────────────────────────────────────────────────────
const SUMMARY = {"capex":1000000,"irr":8.28,"moic_u":2.206,"moic_d":0.894,"pw10":-106.09,"net_pw10":-1106.09,"tot_cf":1205.74,"tot_dcf":-106.09,"payout":2035,"months":487,"life":40.6,"tot_oil_mbbl":104.37,"tot_gas_mmcf":215.64,"tot_rev":5619.14,"tot_cost":3019.4,"tot_tax":394.0};

const PW_PROFILE = [{"rate":0.0,"pw":1205.74},{"rate":5.0,"pw":290.49},{"rate":8.0,"pw":19.75},{"rate":10.0,"pw":-106.09},{"rate":12.0,"pw":-203.84},{"rate":15.0,"pw":-314.65},{"rate":20.0,"pw":-440.25},{"rate":25.0,"pw":-523.3},{"rate":30.0,"pw":-581.98},{"rate":40.0,"pw":-658.93},{"rate":50.0,"pw":-706.78},{"rate":60.0,"pw":-739.17}];

// Raw monthly data (487 rows) — embedded inline
const RAW_MONTHLY = [{"t":0,"year":2026,"month":1,"q_oil":316.6365,"q_gas":842.9777,"oil_net":257.267,"gas_net":684.919,"rev":17661.17,"tax":1253.92,"cost":6200.0,"capex":1000000.0,"cf":-989792.75,"disc_cf":-985869.82},{"t":1,"year":2026,"month":2,"q_oil":316.09,"q_gas":840.44,"oil_net":256.823,"gas_net":682.859,"rev":17627.19,"tax":1251.42,"cost":6200.0,"capex":0.0,"cf":10175.77,"disc_cf":10055.25},{"t":2,"year":2026,"month":3,"q_oil":315.545,"q_gas":837.91,"oil_net":256.38,"gas_net":680.806,"rev":17593.27,"tax":1248.93,"cost":6200.0,"capex":0.0,"cf":10144.34,"disc_cf":9944.9},{"t":11,"year":2026,"month":12,"q_oil":310.694,"q_gas":815.67,"oil_net":252.44,"gas_net":662.48,"rev":17274.42,"tax":1225.35,"cost":6200.0,"capex":0.0,"cf":9849.07,"disc_cf":9374.72},{"t":12,"year":2027,"month":1,"q_oil":310.142,"q_gas":813.06,"oil_net":251.99,"gas_net":660.36,"rev":17242.63,"tax":1223.09,"cost":6200.0,"capex":0.0,"cf":9819.54,"disc_cf":9268.23},{"t":23,"year":2027,"month":12,"q_oil":304.318,"q_gas":787.4,"oil_net":247.26,"gas_net":639.51,"rev":16903.74,"tax":1198.93,"cost":6200.0,"capex":0.0,"cf":9504.81,"disc_cf":8370.71},{"t":24,"year":2028,"month":1,"q_oil":303.801,"q_gas":785.04,"oil_net":246.84,"gas_net":637.59,"rev":16874.05,"tax":1196.82,"cost":6200.0,"capex":0.0,"cf":9477.23,"disc_cf":8283.57},{"t":48,"year":2030,"month":1,"q_oil":291.854,"q_gas":731.91,"oil_net":237.13,"gas_net":594.43,"rev":16192.45,"tax":1148.43,"cost":6200.0,"capex":0.0,"cf":8844.02,"disc_cf":6675.09},{"t":60,"year":2031,"month":1,"q_oil":286.19,"q_gas":706.55,"oil_net":232.53,"gas_net":574.07,"rev":15877.75,"tax":1126.13,"cost":6200.0,"capex":0.0,"cf":8551.62,"disc_cf":5630.8},{"t":96,"year":2034,"month":1,"q_oil":268.12,"q_gas":629.62,"oil_net":217.85,"gas_net":511.69,"rev":14872.31,"tax":1054.99,"cost":6200.0,"capex":0.0,"cf":7617.32,"disc_cf":3690.6},{"t":108,"year":2035,"month":1,"q_oil":263.16,"q_gas":609.62,"oil_net":213.82,"gas_net":495.44,"rev":14590.01,"tax":1034.92,"cost":6200.0,"capex":0.0,"cf":7355.09,"disc_cf":3283.32},{"t":120,"year":2036,"month":1,"q_oil":258.31,"q_gas":590.28,"oil_net":209.88,"gas_net":479.6,"rev":14313.79,"tax":1015.6,"cost":6200.0,"capex":0.0,"cf":7098.19,"disc_cf":2930.97},{"t":180,"year":2041,"month":1,"q_oil":234.29,"q_gas":492.5,"oil_net":190.36,"gas_net":400.16,"rev":12973.4,"tax":919.99,"cost":6200.0,"capex":0.0,"cf":5853.41,"disc_cf":1577.89},{"t":240,"year":2046,"month":1,"q_oil":213.38,"q_gas":411.82,"oil_net":173.37,"gas_net":334.48,"rev":11793.13,"tax":836.38,"cost":6200.0,"capex":0.0,"cf":4756.75,"disc_cf":882.23},{"t":300,"year":2051,"month":1,"q_oil":194.64,"q_gas":345.0,"oil_net":158.14,"gas_net":280.31,"rev":10737.33,"tax":761.4,"cost":6200.0,"capex":0.0,"cf":3775.93,"disc_cf":481.84},{"t":360,"year":2056,"month":1,"q_oil":177.88,"q_gas":289.86,"oil_net":144.52,"gas_net":235.57,"rev":9790.75,"tax":694.5,"cost":6200.0,"capex":0.0,"cf":2896.25,"disc_cf":254.74},{"t":420,"year":2061,"month":1,"q_oil":163.0,"q_gas":245.12,"oil_net":132.44,"gas_net":199.16,"rev":8939.4,"tax":634.01,"cost":6200.0,"capex":0.0,"cf":2105.39,"disc_cf":127.5},{"t":480,"year":2066,"month":1,"q_oil":149.8,"q_gas":208.48,"oil_net":121.72,"gas_net":169.39,"rev":8174.04,"tax":579.72,"cost":6200.0,"capex":0.0,"cf":1394.32,"disc_cf":58.14},{"t":486,"year":2066,"month":7,"q_oil":137.67,"q_gas":192.0,"oil_net":111.86,"gas_net":155.98,"rev":7504.98,"tax":532.2,"cost":6200.0,"capex":0.0,"cf":772.78,"disc_cf":31.64}];

const ANNUAL = [{"year":2026,"oil_gross":3763.79,"gas_gross":9950.07,"oil_net":3058.08,"gas_net":8084.43,"rev":209706.13,"tax":14883.25,"cost":74400.0,"capex":1000000.0,"cf":-879577.12,"disc_cf":-881141.0,"cum_disc_cf":-881141.0,"cum_cf":-879577.12},{"year":2027,"oil_gross":3686.59,"gas_gross":9596.84,"oil_net":2995.35,"gas_net":7797.43,"rev":204920.31,"tax":14531.7,"cost":74400.0,"capex":0.0,"cf":115988.61,"disc_cf":100604.84,"cum_disc_cf":-780536.14,"cum_cf":-763588.51},{"year":2028,"oil_gross":3610.98,"gas_gross":9256.15,"oil_net":2933.92,"gas_net":7520.62,"rev":200249.86,"tax":14189.01,"cost":74400.0,"capex":0.0,"cf":111660.85,"disc_cf":88046.8,"cum_disc_cf":-692489.34,"cum_cf":-651927.66},{"year":2029,"oil_gross":3536.92,"gas_gross":8927.56,"oil_net":2873.75,"gas_net":7253.64,"rev":195691.8,"tax":13854.93,"cost":74400.0,"capex":0.0,"cf":107436.87,"disc_cf":77015.0,"cum_disc_cf":-615474.36,"cum_cf":-544490.78},{"year":2030,"oil_gross":3464.38,"gas_gross":8610.63,"oil_net":2814.8,"gas_net":6996.14,"rev":191243.23,"tax":13529.23,"cost":74400.0,"capex":0.0,"cf":103314.01,"disc_cf":67327.17,"cum_disc_cf":-548147.19,"cum_cf":-441176.78},{"year":2031,"oil_gross":3393.45,"gas_gross":8304.82,"oil_net":2757.24,"gas_net":6747.41,"rev":186900.28,"tax":13261.31,"cost":74400.0,"capex":0.0,"cf":99238.97,"disc_cf":58525.97,"cum_disc_cf":-489621.22,"cum_cf":-341937.8},{"year":2032,"oil_gross":3324.0,"gas_gross":8009.78,"oil_net":2700.98,"gas_net":6507.94,"rev":182658.63,"tax":12961.37,"cost":74400.0,"capex":0.0,"cf":95297.26,"disc_cf":50970.52,"cum_disc_cf":-438650.7,"cum_cf":-246640.55},{"year":2033,"oil_gross":3256.04,"gas_gross":7725.25,"oil_net":2645.04,"gas_net":6276.76,"rev":178515.45,"tax":12668.06,"cost":74400.0,"capex":0.0,"cf":91447.39,"disc_cf":44437.11,"cum_disc_cf":-394213.59,"cum_cf":-155193.16},{"year":2034,"oil_gross":3189.55,"gas_gross":7450.95,"oil_net":2591.38,"gas_net":6053.9,"rev":174468.17,"tax":12382.07,"cost":74400.0,"capex":0.0,"cf":87686.1,"disc_cf":38726.56,"cum_disc_cf":-355487.03,"cum_cf":-67507.06},{"year":2035,"oil_gross":3124.49,"gas_gross":7186.6,"oil_net":2538.9,"gas_net":5838.36,"rev":170514.38,"tax":12103.52,"cost":74400.0,"capex":0.0,"cf":84010.86,"disc_cf":33748.0,"cum_disc_cf":-321739.03,"cum_cf":16503.8},{"year":2036,"oil_gross":3060.88,"gas_gross":6931.87,"oil_net":2487.71,"gas_net":5631.08,"rev":166651.77,"tax":11831.95,"cost":74400.0,"capex":0.0,"cf":80419.82,"disc_cf":29434.51,"cum_disc_cf":-292304.52,"cum_cf":96923.62},{"year":2037,"oil_gross":2998.69,"gas_gross":6686.49,"oil_net":2436.44,"gas_net":5431.02,"rev":162876.86,"tax":11557.48,"cost":74400.0,"capex":0.0,"cf":76919.38,"disc_cf":25678.32,"cum_disc_cf":-266626.2,"cum_cf":173843.0},{"year":2038,"oil_gross":2937.91,"gas_gross":6450.15,"oil_net":2386.85,"gas_net":5240.75,"rev":159188.57,"tax":11294.52,"cost":74400.0,"capex":0.0,"cf":73494.05,"disc_cf":22391.6,"cum_disc_cf":-244234.6,"cum_cf":247337.05},{"year":2039,"oil_gross":2878.53,"gas_gross":6222.55,"oil_net":2338.56,"gas_net":5055.74,"rev":155583.1,"tax":11037.12,"cost":74400.0,"capex":0.0,"cf":70145.98,"disc_cf":19513.91,"cum_disc_cf":-224720.69,"cum_cf":317483.03},{"year":2040,"oil_gross":2820.54,"gas_gross":6003.41,"oil_net":2291.69,"gas_net":4877.77,"rev":152058.57,"tax":10785.8,"cost":74400.0,"capex":0.0,"cf":66872.77,"disc_cf":17010.34,"cum_disc_cf":-207710.35,"cum_cf":384355.8},{"year":2041,"oil_gross":2763.92,"gas_gross":5792.41,"oil_net":2245.68,"gas_net":4706.46,"rev":148611.75,"tax":10539.72,"cost":74400.0,"capex":0.0,"cf":63672.03,"disc_cf":14826.27,"cum_disc_cf":-192884.08,"cum_cf":448027.83},{"year":2042,"oil_gross":2708.65,"gas_gross":5589.23,"oil_net":2200.98,"gas_net":4541.25,"rev":145240.71,"tax":10299.48,"cost":74400.0,"capex":0.0,"cf":60541.23,"disc_cf":12929.95,"cum_disc_cf":-179954.13,"cum_cf":508569.06},{"year":2043,"oil_gross":2654.72,"gas_gross":5393.57,"oil_net":2157.21,"gas_net":4381.99,"rev":141943.28,"tax":10064.38,"cost":74400.0,"capex":0.0,"cf":57478.9,"disc_cf":11271.35,"cum_disc_cf":-168682.78,"cum_cf":566047.96},{"year":2044,"oil_gross":2602.1,"gas_gross":5205.12,"oil_net":2114.21,"gas_net":4228.66,"rev":138717.11,"tax":9834.38,"cost":74400.0,"capex":0.0,"cf":54482.73,"disc_cf":9820.39,"cum_disc_cf":-158862.39,"cum_cf":620530.69},{"year":2045,"oil_gross":2550.78,"gas_gross":5023.59,"oil_net":2072.26,"gas_net":4081.67,"rev":135560.98,"tax":9614.7,"cost":74400.0,"capex":0.0,"cf":51546.28,"disc_cf":8546.77,"cum_disc_cf":-150315.62,"cum_cf":672076.97},{"year":2046,"oil_gross":2500.73,"gas_gross":4848.65,"oil_net":2031.09,"gas_net":3939.53,"rev":132473.14,"tax":9399.8,"cost":74400.0,"capex":0.0,"cf":48673.34,"disc_cf":7437.91,"cum_disc_cf":-142877.71,"cum_cf":720750.31},{"year":2047,"oil_gross":2451.93,"gas_gross":4679.98,"oil_net":1991.19,"gas_net":3802.23,"rev":129452.44,"tax":9188.93,"cost":74400.0,"capex":0.0,"cf":45863.51,"disc_cf":6474.65,"cum_disc_cf":-136403.06,"cum_cf":766613.82},{"year":2048,"oil_gross":2404.36,"gas_gross":4517.29,"oil_net":1952.54,"gas_net":3670.17,"rev":126496.89,"tax":8984.09,"cost":74400.0,"capex":0.0,"cf":43112.8,"disc_cf":5637.99,"cum_disc_cf":-130765.07,"cum_cf":809726.62},{"year":2049,"oil_gross":2357.99,"gas_gross":4360.27,"oil_net":1915.93,"gas_net":3542.72,"rev":123604.85,"tax":8780.14,"cost":74400.0,"capex":0.0,"cf":40424.71,"disc_cf":4912.51,"cum_disc_cf":-125852.56,"cum_cf":850151.33},{"year":2050,"oil_gross":2312.81,"gas_gross":4208.62,"oil_net":1879.16,"gas_net":3419.5,"rev":120774.77,"tax":8582.07,"cost":74400.0,"capex":0.0,"cf":37792.7,"disc_cf":4282.57,"cum_disc_cf":-121569.99,"cum_cf":887944.03},{"year":2051,"oil_gross":2268.78,"gas_gross":4062.04,"oil_net":1843.38,"gas_net":3300.48,"rev":118004.7,"tax":8389.87,"cost":74400.0,"capex":0.0,"cf":35214.83,"disc_cf":3734.08,"cum_disc_cf":-117835.91,"cum_cf":923158.86},{"year":2052,"oil_gross":2225.89,"gas_gross":3920.23,"oil_net":1808.59,"gas_net":3185.94,"rev":115294.16,"tax":8201.61,"cost":74400.0,"capex":0.0,"cf":32692.55,"disc_cf":3254.44,"cum_disc_cf":-114581.47,"cum_cf":955851.41},{"year":2053,"oil_gross":2184.1,"gas_gross":3782.91,"oil_net":1774.58,"gas_net":3073.36,"rev":112641.49,"tax":8019.24,"cost":74400.0,"capex":0.0,"cf":30222.25,"disc_cf":2835.89,"cum_disc_cf":-111745.58,"cum_cf":986073.66},{"year":2054,"oil_gross":2143.41,"gas_gross":3649.79,"oil_net":1741.52,"gas_net":2965.46,"rev":110045.78,"tax":7841.25,"cost":74400.0,"capex":0.0,"cf":27804.53,"disc_cf":2468.37,"cum_disc_cf":-109277.21,"cum_cf":1013878.19},{"year":2055,"oil_gross":2103.78,"gas_gross":3520.59,"oil_net":1709.32,"gas_net":2860.48,"rev":107505.41,"tax":7669.28,"cost":74400.0,"capex":0.0,"cf":25436.13,"disc_cf":2151.86,"cum_disc_cf":-107125.35,"cum_cf":1039314.32},{"year":2056,"oil_gross":2065.2,"gas_gross":3395.0,"oil_net":1677.98,"gas_net":2758.37,"rev":105019.09,"tax":7501.94,"cost":74400.0,"capex":0.0,"cf":23117.15,"disc_cf":1876.97,"cum_disc_cf":-105248.38,"cum_cf":1062431.47},{"year":2057,"oil_gross":2027.64,"gas_gross":3272.77,"oil_net":1647.46,"gas_net":2659.38,"rev":102585.94,"tax":7337.65,"cost":74400.0,"capex":0.0,"cf":20848.29,"disc_cf":1637.41,"cum_disc_cf":-103610.97,"cum_cf":1083279.76},{"year":2058,"oil_gross":1991.07,"gas_gross":3153.63,"oil_net":1617.74,"gas_net":2563.33,"rev":100204.51,"tax":7179.57,"cost":74400.0,"capex":0.0,"cf":18624.94,"disc_cf":1430.42,"cum_disc_cf":-102180.55,"cum_cf":1101904.7},{"year":2059,"oil_gross":1955.47,"gas_gross":3037.32,"oil_net":1589.07,"gas_net":2470.24,"rev":97874.63,"tax":7025.63,"cost":74400.0,"capex":0.0,"cf":16449.0,"disc_cf":1249.56,"cum_disc_cf":-100930.99,"cum_cf":1118353.7},{"year":2060,"oil_gross":1920.81,"gas_gross":2923.59,"oil_net":1561.16,"gas_net":2379.67,"rev":95593.96,"tax":6875.01,"cost":74400.0,"capex":0.0,"cf":14318.95,"disc_cf":1090.59,"cum_disc_cf":-99840.4,"cum_cf":1132672.65},{"year":2061,"oil_gross":1887.07,"gas_gross":2812.22,"oil_net":1533.24,"gas_net":2285.48,"rev":93361.61,"tax":6726.64,"cost":74400.0,"capex":0.0,"cf":12234.97,"disc_cf":952.0,"cum_disc_cf":-98888.4,"cum_cf":1144907.62},{"year":2062,"oil_gross":1854.22,"gas_gross":2703.95,"oil_net":1506.55,"gas_net":2198.71,"rev":91176.63,"tax":6578.78,"cost":74400.0,"capex":0.0,"cf":10197.85,"disc_cf":758.75,"cum_disc_cf":-98129.65,"cum_cf":1155105.47},{"year":2063,"oil_gross":1822.25,"gas_gross":2598.53,"oil_net":1480.55,"gas_net":2110.68,"rev":89037.81,"tax":6440.19,"cost":74400.0,"capex":0.0,"cf":8197.62,"disc_cf":603.17,"cum_disc_cf":-97526.48,"cum_cf":1163303.09},{"year":2064,"oil_gross":1791.13,"gas_gross":2495.76,"oil_net":1455.92,"gas_net":2027.55,"rev":86944.37,"tax":6301.73,"cost":74400.0,"capex":0.0,"cf":6242.64,"disc_cf":456.67,"cum_disc_cf":-97069.81,"cum_cf":1169545.73},{"year":2065,"oil_gross":1760.84,"gas_gross":2395.42,"oil_net":1430.94,"gas_net":1946.22,"rev":84894.7,"tax":6166.01,"cost":74400.0,"capex":0.0,"cf":4328.69,"disc_cf":305.49,"cum_disc_cf":-96764.32,"cum_cf":1173874.42},{"year":2066,"oil_gross":877.72,"gas_gross":1147.4,"oil_net":713.4,"gas_net":932.01,"rev":42293.68,"tax":3010.47,"cost":37200.0,"capex":0.0,"cf":2083.21,"disc_cf":146.06,"cum_disc_cf":-96618.26,"cum_cf":1175957.63}];

// ── COLOUR PALETTE ───────────────────────────────────────────────────────────
const C = {
  navy:"#1a3a5c", steel:"#2d6a9f", teal:"#1abc9c", orange:"#e67e22",
  red:"#c0392b", green:"#27ae60", purple:"#8e44ad", gold:"#f39c12",
  lblue:"#85c1e9", ltred:"#f1948a", ltgreen:"#82e0aa"
};

const fmt = (n, dp=2) => n == null ? "—" : Number(n).toLocaleString("en-US",{minimumFractionDigits:dp,maximumFractionDigits:dp});
const fmtPct = n => `${fmt(n,2)}%`;
const fmtM = (n,dp=2) => `${fmt(n/1000,dp)} M$`;

// ── CUSTOM TOOLTIP ────────────────────────────────────────────────────────────
const TT = ({active,payload,label,unit=""}) => {
  if(!active||!payload?.length) return null;
  return (
    <div style={{background:"rgba(255,255,255,0.96)",border:"1px solid #ddd",borderRadius:6,padding:"8px 12px",fontSize:11}}>
      <div style={{fontWeight:700,marginBottom:4,color:C.navy}}>{label}</div>
      {payload.map((p,i)=>(
        <div key={i} style={{color:p.color||"#333"}}>{p.name}: <b>{fmt(p.value)}{unit}</b></div>
      ))}
    </div>
  );
};

// ── KPI CARD ──────────────────────────────────────────────────────────────────
const KPI = ({label,value,sub,color=C.navy,bg="#eef4fb"}) => (
  <div style={{background:bg,border:`2px solid ${color}`,borderRadius:8,padding:"10px 14px",minWidth:130,flex:1}}>
    <div style={{fontSize:10,color:"#666",fontWeight:600,textTransform:"uppercase",letterSpacing:0.5}}>{label}</div>
    <div style={{fontSize:20,fontWeight:800,color,lineHeight:1.2,marginTop:2}}>{value}</div>
    {sub && <div style={{fontSize:10,color:"#888",marginTop:2}}>{sub}</div>}
  </div>
);

// ── SECTION HEADER ────────────────────────────────────────────────────────────
const SHdr = ({title,color=C.navy}) => (
  <div style={{background:color,color:"#fff",padding:"7px 14px",borderRadius:6,fontWeight:700,fontSize:12,
    letterSpacing:1,marginTop:20,marginBottom:10,textTransform:"uppercase"}}>{title}</div>
);

// ── CHART WRAPPER ─────────────────────────────────────────────────────────────
const ChartBox = ({title,children,height=220}) => (
  <div style={{background:"#fff",border:"1px solid #dde3ec",borderRadius:8,padding:"10px 14px",flex:1,minWidth:280}}>
    <div style={{fontWeight:700,fontSize:11,color:C.navy,marginBottom:6}}>{title}</div>
    <ResponsiveContainer width="100%" height={height}>{children}</ResponsiveContainer>
  </div>
);

// ── ANNUAL TABLE ──────────────────────────────────────────────────────────────
const AnnualTable = () => {
  const show = ANNUAL.slice(0,15);
  return (
    <div style={{overflowX:"auto"}}>
      <table style={{width:"100%",borderCollapse:"collapse",fontSize:10}}>
        <thead>
          <tr style={{background:C.navy,color:"#fff"}}>
            {["Year","Oil Gross\n(Mbbl)","Gas Gross\n(MMcf)","Revenue\n(M$)","Costs\n(M$)","Taxes\n(M$)","CAPEX\n(M$)","Net CF\n(M$)","Disc CF\n(M$)","Cum Disc CF\n(M$)"].map((h,i)=>(
              <th key={i} style={{padding:"5px 8px",textAlign:"right",whiteSpace:"pre",fontWeight:700,fontSize:9}}>{h}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {show.map((r,i)=>{
            const bg = i%2===0?"#f8fafd":"#fff";
            const cfColor = r.cf<0?"#c0392b":"#1a7a40";
            const cdcfColor = r.cum_disc_cf<0?"#c0392b":"#1a7a40";
            return (
              <tr key={r.year} style={{background:bg}}>
                <td style={{padding:"3px 8px",fontWeight:700,textAlign:"right",color:C.navy}}>{r.year}</td>
                <td style={{padding:"3px 8px",textAlign:"right"}}>{fmt(r.oil_gross/1000,3)}</td>
                <td style={{padding:"3px 8px",textAlign:"right"}}>{fmt(r.gas_gross/1000,3)}</td>
                <td style={{padding:"3px 8px",textAlign:"right"}}>{fmt(r.rev/1000,2)}</td>
                <td style={{padding:"3px 8px",textAlign:"right"}}>{fmt(r.cost/1000,2)}</td>
                <td style={{padding:"3px 8px",textAlign:"right"}}>{fmt(r.tax/1000,2)}</td>
                <td style={{padding:"3px 8px",textAlign:"right",color:r.capex>0?"#2471a3":"inherit"}}>{r.capex>0?fmt(r.capex/1000,2):"—"}</td>
                <td style={{padding:"3px 8px",textAlign:"right",fontWeight:600,color:cfColor}}>{fmt(r.cf/1000,2)}</td>
                <td style={{padding:"3px 8px",textAlign:"right",color:cfColor}}>{fmt(r.disc_cf/1000,2)}</td>
                <td style={{padding:"3px 8px",textAlign:"right",fontWeight:600,color:cdcfColor}}>{fmt(r.cum_disc_cf/1000,2)}</td>
              </tr>
            );
          })}
          <tr style={{background:C.navy,color:"#fff",fontWeight:700}}>
            <td style={{padding:"4px 8px",textAlign:"right"}}>TOTAL</td>
            <td style={{padding:"4px 8px",textAlign:"right"}}>{fmt(SUMMARY.tot_oil_mbbl,2)}</td>
            <td style={{padding:"4px 8px",textAlign:"right"}}>{fmt(SUMMARY.tot_gas_mmcf,2)}</td>
            <td style={{padding:"4px 8px",textAlign:"right"}}>{fmt(SUMMARY.tot_rev/1000,2)}</td>
            <td style={{padding:"4px 8px",textAlign:"right"}}>{fmt(SUMMARY.tot_cost/1000,2)}</td>
            <td style={{padding:"4px 8px",textAlign:"right"}}>{fmt(SUMMARY.tot_tax/1000,2)}</td>
            <td style={{padding:"4px 8px",textAlign:"right"}}>{fmt(1000/1000,2)}</td>
            <td style={{padding:"4px 8px",textAlign:"right"}}>{fmt(SUMMARY.tot_cf,2)}</td>
            <td style={{padding:"4px 8px",textAlign:"right"}}>—</td>
            <td style={{padding:"4px 8px",textAlign:"right"}}>{fmt(SUMMARY.pw10,2)}</td>
          </tr>
        </tbody>
      </table>
    </div>
  );
};

// ── MAIN APP ──────────────────────────────────────────────────────────────────
export default function App() {
  const [tab, setTab] = useState("prod");
  const s = SUMMARY;
  const irrColor = s.irr >= 10 ? C.green : s.irr >= 0 ? C.orange : C.red;
  const pw10Color = s.pw10 >= 0 ? C.green : C.red;

  // Data prep
  const annualChartData = ANNUAL.map(r => ({
    year: r.year,
    oil_mbbl:   +(r.oil_gross/1000).toFixed(3),
    gas_mmcf:   +(r.gas_gross/1000).toFixed(3),
    oil_net:    +(r.oil_net/1000).toFixed(3),
    gas_net:    +(r.gas_net/1000).toFixed(3),
    rev_m:      +(r.rev/1000).toFixed(2),
    cost_m:     +(r.cost/1000).toFixed(2),
    tax_m:      +(r.tax/1000).toFixed(2),
    capex_m:    +(r.capex/1000).toFixed(2),
    cf_m:       +(r.cf/1000).toFixed(2),
    disc_cf_m:  +(r.disc_cf/1000).toFixed(2),
    cum_dcf_m:  +(r.cum_disc_cf/1000).toFixed(2),
    cum_cf_m:   +(r.cum_cf/1000).toFixed(2),
  }));

  const moData = RAW_MONTHLY.map(r => ({
    t: r.t, label: `${r.year}-${String(r.month).padStart(2,'0')}`,
    q_oil: +r.q_oil.toFixed(1), q_gas: +r.q_gas.toFixed(1),
    oil_net: +r.oil_net.toFixed(1), gas_net: +r.gas_net.toFixed(1),
    cf_m: +(r.cf/1000).toFixed(3), disc_cf_m: +(r.disc_cf/1000).toFixed(3),
  }));

  const tabStyle = (k) => ({
    padding:"7px 16px",cursor:"pointer",fontWeight:600,fontSize:11,
    borderBottom: tab===k ? `3px solid ${C.steel}` : "3px solid transparent",
    color: tab===k ? C.steel : "#666",
    background:"none",border:"none",borderBottom: tab===k ? `3px solid ${C.steel}` : "3px solid transparent",
  });

  return (
    <div style={{fontFamily:"Arial,sans-serif",background:"#f0f4f9",minHeight:"100vh",padding:16}}>

      {/* TITLE */}
      <div style={{background:C.navy,color:"#fff",padding:"12px 20px",borderRadius:8,marginBottom:12}}>
        <div style={{fontSize:16,fontWeight:800,letterSpacing:0.5}}>OIL & GAS ECONOMIC PROJECTION</div>
        <div style={{fontSize:10,opacity:0.8,marginTop:2}}>
          Cotton Valley · TX · WI 100% · NRI 81.25% · Oil $58/bbl · Gas $4.00/Mcf · CAPEX $1,000,000 · Disc. 10% · Eval 01/01/2026
        </div>
      </div>

      {/* KPI BANNER */}
      <div style={{display:"flex",gap:8,flexWrap:"wrap",marginBottom:12}}>
        <KPI label="IRR" value={`${s.irr}%`} sub="Annual" color={irrColor} bg={s.irr>=10?"#eafaf1":"#fef9e7"}/>
        <KPI label="MOIC (Undisc.)" value={`${s.moic_u}x`} sub="Op. CF / CAPEX" color={C.green} bg="#eafaf1"/>
        <KPI label="MOIC (Disc. 10%)" value={`${s.moic_d}x`} sub="PW op. CF / CAPEX" color={C.orange} bg="#fef9e7"/>
        <KPI label="PW @ 10%" value={`${fmt(s.pw10)} M$`} sub="Net of CAPEX" color={pw10Color} bg={s.pw10>=0?"#eafaf1":"#fdedec"}/>
        <KPI label="Net CF (Undisc.)" value={`${fmt(s.tot_cf)} M$`} sub="After CAPEX" color={C.steel}/>
        <KPI label="Payout Year" value={s.payout} sub={`${s.payout-2026} yrs from start`} color={C.purple} bg="#f5eef8"/>
        <KPI label="Project Life" value={`${s.life} yrs`} sub={`${s.months} months`} color={C.navy}/>
        <KPI label="Total Oil" value={`${fmt(s.tot_oil_mbbl,1)} Mbbl`} sub="Gross EUR" color="#7d6608" bg="#fefde7"/>
        <KPI label="Total Gas" value={`${fmt(s.tot_gas_mmcf,1)} MMcf`} sub="Gross EUR" color="#117864" bg="#eafaf1"/>
      </div>

      {/* TABS */}
      <div style={{display:"flex",borderBottom:"1px solid #dde3ec",marginBottom:12,background:"#fff",borderRadius:"8px 8px 0 0",padding:"0 8px"}}>
        {[["prod","📉 Production"],["econ","💰 Economics"],["cf","📊 Cash Flow"],["pw","📈 PW Profile"],["table","📋 Annual Table"]].map(([k,lbl])=>(
          <button key={k} style={tabStyle(k)} onClick={()=>setTab(k)}>{lbl}</button>
        ))}
      </div>

      {/* ── PRODUCTION TAB ── */}
      {tab==="prod" && (
        <div>
          <SHdr title="Production — Monthly Decline Curves"/>
          <div style={{display:"flex",gap:10,flexWrap:"wrap",marginBottom:10}}>
            <ChartBox title="Oil Gross Rate (bbl/mo) — Monthly">
              <AreaChart data={moData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#eee"/>
                <XAxis dataKey="label" tick={{fontSize:8}} interval={60}/>
                <YAxis tick={{fontSize:9}} tickFormatter={v=>v.toFixed(0)}/>
                <Tooltip content={<TT unit=" bbl/mo"/>}/>
                <Area type="monotone" dataKey="q_oil" name="Oil Gross" stroke={C.navy} fill={C.navy} fillOpacity={0.12} strokeWidth={1.5}/>
              </AreaChart>
            </ChartBox>
            <ChartBox title="Gas Gross Rate (Mcf/mo) — Monthly">
              <AreaChart data={moData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#eee"/>
                <XAxis dataKey="label" tick={{fontSize:8}} interval={60}/>
                <YAxis tick={{fontSize:9}}/>
                <Tooltip content={<TT unit=" Mcf/mo"/>}/>
                <Area type="monotone" dataKey="q_gas" name="Gas Gross" stroke={C.teal} fill={C.teal} fillOpacity={0.12} strokeWidth={1.5}/>
              </AreaChart>
            </ChartBox>
          </div>
          <div style={{display:"flex",gap:10,flexWrap:"wrap",marginBottom:10}}>
            <ChartBox title="Oil Net Rate (bbl/mo)">
              <AreaChart data={moData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#eee"/>
                <XAxis dataKey="label" tick={{fontSize:8}} interval={60}/>
                <YAxis tick={{fontSize:9}}/>
                <Tooltip content={<TT unit=" bbl/mo"/>}/>
                <Area type="monotone" dataKey="oil_net" name="Oil Net" stroke={C.steel} fill={C.steel} fillOpacity={0.12} strokeWidth={1.5}/>
              </AreaChart>
            </ChartBox>
            <ChartBox title="Gas Net Rate (Mcf/mo)">
              <AreaChart data={moData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#eee"/>
                <XAxis dataKey="label" tick={{fontSize:8}} interval={60}/>
                <YAxis tick={{fontSize:9}}/>
                <Tooltip content={<TT unit=" Mcf/mo"/>}/>
                <Area type="monotone" dataKey="gas_net" name="Gas Net" stroke="#16a085" fill="#16a085" fillOpacity={0.12} strokeWidth={1.5}/>
              </AreaChart>
            </ChartBox>
          </div>
          <SHdr title="Production — Annual Volumes"/>
          <div style={{display:"flex",gap:10,flexWrap:"wrap"}}>
            <ChartBox title="Annual Oil — Gross vs Net (Mbbl)">
              <BarChart data={annualChartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#eee"/>
                <XAxis dataKey="year" tick={{fontSize:8}} interval={4}/>
                <YAxis tick={{fontSize:9}}/>
                <Tooltip content={<TT unit=" Mbbl"/>}/>
                <Legend iconSize={10} wrapperStyle={{fontSize:10}}/>
                <Bar dataKey="oil_mbbl" name="Gross" fill={C.navy} opacity={0.85} radius={[2,2,0,0]}/>
                <Bar dataKey="oil_net" name="Net" fill={C.lblue} opacity={0.85} radius={[2,2,0,0]}/>
              </BarChart>
            </ChartBox>
            <ChartBox title="Annual Gas — Gross vs Net (MMcf)">
              <BarChart data={annualChartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#eee"/>
                <XAxis dataKey="year" tick={{fontSize:8}} interval={4}/>
                <YAxis tick={{fontSize:9}}/>
                <Tooltip content={<TT unit=" MMcf"/>}/>
                <Legend iconSize={10} wrapperStyle={{fontSize:10}}/>
                <Bar dataKey="gas_mmcf" name="Gross" fill={C.teal} opacity={0.85} radius={[2,2,0,0]}/>
                <Bar dataKey="gas_net" name="Net" fill="#76d7c4" opacity={0.85} radius={[2,2,0,0]}/>
              </BarChart>
            </ChartBox>
          </div>
        </div>
      )}

      {/* ── ECONOMICS TAB ── */}
      {tab==="econ" && (
        <div>
          <SHdr title="Revenue, Costs & Taxes (Annual, M$)"/>
          <div style={{display:"flex",gap:10,flexWrap:"wrap",marginBottom:10}}>
            <ChartBox title="Annual Revenue — Net (M$/yr)">
              <BarChart data={annualChartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#eee"/>
                <XAxis dataKey="year" tick={{fontSize:8}} interval={4}/>
                <YAxis tick={{fontSize:9}}/>
                <Tooltip content={<TT unit=" M$"/>}/>
                <Bar dataKey="rev_m" name="Revenue" fill={C.green} opacity={0.85} radius={[2,2,0,0]}/>
              </BarChart>
            </ChartBox>
            <ChartBox title="Annual Operating Costs (M$/yr)">
              <BarChart data={annualChartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#eee"/>
                <XAxis dataKey="year" tick={{fontSize:8}} interval={4}/>
                <YAxis tick={{fontSize:9}}/>
                <Tooltip content={<TT unit=" M$"/>}/>
                <Bar dataKey="cost_m" name="LOE" fill={C.red} opacity={0.82} radius={[2,2,0,0]}/>
              </BarChart>
            </ChartBox>
          </div>
          <div style={{display:"flex",gap:10,flexWrap:"wrap",marginBottom:10}}>
            <ChartBox title="Annual Taxes (M$/yr)">
              <BarChart data={annualChartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#eee"/>
                <XAxis dataKey="year" tick={{fontSize:8}} interval={4}/>
                <YAxis tick={{fontSize:9}}/>
                <Tooltip content={<TT unit=" M$"/>}/>
                <Bar dataKey="tax_m" name="Taxes" fill={C.purple} opacity={0.82} radius={[2,2,0,0]}/>
              </BarChart>
            </ChartBox>
            <ChartBox title="Revenue vs Costs Waterfall (M$/yr)">
              <ComposedChart data={annualChartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#eee"/>
                <XAxis dataKey="year" tick={{fontSize:8}} interval={4}/>
                <YAxis tick={{fontSize:9}}/>
                <Tooltip content={<TT unit=" M$"/>}/>
                <Legend iconSize={10} wrapperStyle={{fontSize:10}}/>
                <Bar dataKey="rev_m" name="Revenue" fill={C.green} opacity={0.8} stackId="a"/>
                <Bar dataKey="cost_m" name="Costs" fill={C.red} opacity={0.8} stackId="b"/>
                <Bar dataKey="tax_m" name="Taxes" fill={C.purple} opacity={0.8} stackId="b"/>
              </ComposedChart>
            </ChartBox>
          </div>
          <SHdr title="CAPEX & Investment"/>
          <div style={{display:"flex",gap:10,flexWrap:"wrap"}}>
            <ChartBox title="CAPEX by Year (M$) — one-time at 2026">
              <BarChart data={annualChartData.slice(0,5)}>
                <CartesianGrid strokeDasharray="3 3" stroke="#eee"/>
                <XAxis dataKey="year" tick={{fontSize:9}}/>
                <YAxis tick={{fontSize:9}}/>
                <Tooltip content={<TT unit=" M$"/>}/>
                <Bar dataKey="capex_m" name="CAPEX" fill={C.orange} opacity={0.88} radius={[3,3,0,0]}/>
              </BarChart>
            </ChartBox>
            <ChartBox title="IRR vs Hurdle Rate (10%)">
              <BarChart data={[{label:"IRR",val:s.irr},{label:"Hurdle",val:10}]}>
                <CartesianGrid strokeDasharray="3 3" stroke="#eee"/>
                <XAxis dataKey="label" tick={{fontSize:11}}/>
                <YAxis tick={{fontSize:9}} tickFormatter={v=>`${v}%`} domain={[0,12]}/>
                <Tooltip formatter={v=>`${v}%`}/>
                <Bar dataKey="val" radius={[4,4,0,0]}>
                  {[{fill:s.irr>=10?C.green:C.orange},{fill:"#aaa"}].map((e,i)=>(
                    <rect key={i} fill={e.fill}/>
                  ))}
                </Bar>
              </BarChart>
            </ChartBox>
          </div>
        </div>
      )}

      {/* ── CASH FLOW TAB ── */}
      {tab==="cf" && (
        <div>
          <SHdr title="Cash Flow — Annual (M$)"/>
          <div style={{display:"flex",gap:10,flexWrap:"wrap",marginBottom:10}}>
            <ChartBox title="Annual Non-Discounted CF (M$/yr)" height={240}>
              <ComposedChart data={annualChartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#eee"/>
                <XAxis dataKey="year" tick={{fontSize:8}} interval={4}/>
                <YAxis tick={{fontSize:9}}/>
                <Tooltip content={<TT unit=" M$"/>}/>
                <ReferenceLine y={0} stroke="#888" strokeDasharray="4 2" strokeWidth={1.5}/>
                <Bar dataKey="cf_m" name="Net CF" radius={[2,2,0,0]}
                  fill={C.green}
                  label={false}>
                  {annualChartData.map((e,i)=>(
                    <rect key={i} fill={e.cf_m<0?C.red:C.green}/>
                  ))}
                </Bar>
              </ComposedChart>
            </ChartBox>
            <ChartBox title="Annual Discounted CF @ 10% (M$/yr)" height={240}>
              <BarChart data={annualChartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#eee"/>
                <XAxis dataKey="year" tick={{fontSize:8}} interval={4}/>
                <YAxis tick={{fontSize:9}}/>
                <Tooltip content={<TT unit=" M$"/>}/>
                <ReferenceLine y={0} stroke="#888" strokeDasharray="4 2" strokeWidth={1.5}/>
                <Bar dataKey="disc_cf_m" name="Disc CF" radius={[2,2,0,0]} fill={C.steel} opacity={0.85}/>
              </BarChart>
            </ChartBox>
          </div>
          <div style={{display:"flex",gap:10,flexWrap:"wrap"}}>
            <ChartBox title="Cumulative Non-Discounted CF (M$) — Payout 2035" height={240}>
              <ComposedChart data={annualChartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#eee"/>
                <XAxis dataKey="year" tick={{fontSize:8}} interval={4}/>
                <YAxis tick={{fontSize:9}}/>
                <Tooltip content={<TT unit=" M$"/>}/>
                <ReferenceLine y={0} stroke={C.red} strokeDasharray="4 2" strokeWidth={2} label={{value:"Payout",position:"insideTopLeft",fontSize:9,fill:C.red}}/>
                <Area type="monotone" dataKey="cum_cf_m" name="Cum CF" stroke={C.steel} fill={C.steel} fillOpacity={0.1} strokeWidth={2}/>
              </ComposedChart>
            </ChartBox>
            <ChartBox title="Cumulative Discounted CF @ 10% (M$)" height={240}>
              <ComposedChart data={annualChartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#eee"/>
                <XAxis dataKey="year" tick={{fontSize:8}} interval={4}/>
                <YAxis tick={{fontSize:9}}/>
                <Tooltip content={<TT unit=" M$"/>}/>
                <ReferenceLine y={0} stroke={C.red} strokeDasharray="4 2" strokeWidth={2}/>
                <Area type="monotone" dataKey="cum_dcf_m" name="Cum Disc CF" stroke={C.navy} fill={C.navy} fillOpacity={0.1} strokeWidth={2}/>
              </ComposedChart>
            </ChartBox>
          </div>
        </div>
      )}

      {/* ── PW PROFILE TAB ── */}
      {tab==="pw" && (
        <div>
          <SHdr title="Present Worth Profile — Net of CAPEX (M$)"/>
          <div style={{display:"flex",gap:10,flexWrap:"wrap",marginBottom:10}}>
            <ChartBox title="PW vs Discount Rate (net of $1M CAPEX)" height={300}>
              <ComposedChart data={PW_PROFILE}>
                <CartesianGrid strokeDasharray="3 3" stroke="#eee"/>
                <XAxis dataKey="rate" tick={{fontSize:9}} tickFormatter={v=>`${v}%`} label={{value:"Discount Rate (%)",position:"insideBottom",offset:-2,fontSize:10}}/>
                <YAxis tick={{fontSize:9}} tickFormatter={v=>v.toFixed(0)} label={{value:"PW (M$)",angle:-90,position:"insideLeft",fontSize:10}}/>
                <Tooltip formatter={(v)=>`${fmt(v)} M$`} labelFormatter={v=>`Rate: ${v}%`}/>
                <ReferenceLine y={0} stroke={C.red} strokeDasharray="5 3" strokeWidth={2} label={{value:"NPV=0  →  IRR≈8.28%",position:"insideTopRight",fontSize:9,fill:C.red}}/>
                <ReferenceLine x={10} stroke={C.orange} strokeDasharray="4 2" strokeWidth={1.5} label={{value:"10% hurdle",position:"top",fontSize:9,fill:C.orange}}/>
                <Area type="monotone" dataKey="pw" name="PW (M$)" stroke={C.steel} fill={C.steel} fillOpacity={0.1} strokeWidth={2.5} dot={{r:4,fill:C.steel}}/>
              </ComposedChart>
            </ChartBox>
            <div style={{flex:1,minWidth:260}}>
              <div style={{fontWeight:700,fontSize:11,color:C.navy,marginBottom:8}}>PW TABLE</div>
              <table style={{width:"100%",borderCollapse:"collapse",fontSize:11}}>
                <thead>
                  <tr style={{background:C.navy,color:"#fff"}}>
                    <th style={{padding:"5px 10px",textAlign:"center"}}>Rate</th>
                    <th style={{padding:"5px 10px",textAlign:"right"}}>PW Net (M$)</th>
                    <th style={{padding:"5px 10px",textAlign:"right"}}>PW Op.CF (M$)</th>
                  </tr>
                </thead>
                <tbody>
                  {PW_PROFILE.map((row,i)=>{
                    const highlight = row.rate===10;
                    const bg = highlight?"#deeaf1":(i%2===0?"#f8fafd":"#fff");
                    const pwColor = row.pw>=0?C.green:C.red;
                    const opPw = row.pw+1000; // add back CAPEX 1000 M$
                    return (
                      <tr key={row.rate} style={{background:bg,fontWeight:highlight?700:400}}>
                        <td style={{padding:"4px 10px",textAlign:"center",color:C.navy}}>{row.rate}%</td>
                        <td style={{padding:"4px 10px",textAlign:"right",color:pwColor}}>{fmt(row.pw)}</td>
                        <td style={{padding:"4px 10px",textAlign:"right",color:opPw>=0?C.green:C.red}}>{fmt(opPw)}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>
          <SHdr title="Economic Metrics Summary"/>
          <div style={{display:"grid",gridTemplateColumns:"repeat(auto-fill,minmax(280px,1fr))",gap:10}}>
            {[
              ["CAPEX","$1,000,000","one-time at t=0",C.steel],
              ["IRR (Annual)","8.28%","< 10% hurdle — sub-economic at 10% disc.",C.orange],
              ["MOIC — Undiscounted","2.206x","Total op. CF ÷ CAPEX",C.green],
              ["MOIC — Discounted (10%)","0.893x","PW op. CF ÷ CAPEX  (<1x = -NPV)",C.red],
              ["PW @ 0% (Undisc.)","1,205.74 M$","Total net CF after CAPEX",C.green],
              ["PW @ 8%","19.75 M$","Close to breakeven at 8% disc.",C.teal],
              ["PW @ 10% (Hurdle)","−106.09 M$","Net of $1M CAPEX",C.red],
              ["Payout Year","2035","9 years from start",C.purple],
              ["Project Life","40.6 years","487 months",C.navy],
              ["Total Oil EUR","104.37 Mbbl","Gross cumulative",C.navy],
              ["Total Gas EUR","215.64 MMcf","Gross cumulative",C.teal],
              ["Total Revenue","5,619 M$","Net of royalty",C.green],
            ].map(([label,val,note,color])=>(
              <div key={label} style={{background:"#fff",border:`1px solid #dde3ec`,borderLeft:`4px solid ${color}`,
                borderRadius:6,padding:"10px 14px"}}>
                <div style={{fontSize:10,color:"#888",fontWeight:600,textTransform:"uppercase"}}>{label}</div>
                <div style={{fontSize:17,fontWeight:800,color,marginTop:2}}>{val}</div>
                <div style={{fontSize:10,color:"#999",marginTop:2}}>{note}</div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* ── ANNUAL TABLE TAB ── */}
      {tab==="table" && (
        <div>
          <SHdr title="Annual Economic Summary — First 15 Years (M$ = Thousands of Dollars)"/>
          <AnnualTable/>
          <div style={{fontSize:10,color:"#999",marginTop:8,padding:"0 4px"}}>
            M$ = Thousands of Dollars (TRC convention). Showing years 2026–2040. Total row covers full 40.6-year project life.
            CAPEX of $1,000,000 applied in 2026. Payout achieved in 2035 (cumulative non-discounted CF turns positive).
          </div>
        </div>
      )}

      {/* FOOTER */}
      <div style={{marginTop:16,padding:"8px 14px",background:"#fff",borderRadius:6,border:"1px solid #dde3ec",
        fontSize:9,color:"#999",display:"flex",justifyContent:"space-between",flexWrap:"wrap",gap:4}}>
        <span>Arps Exponential Decline · Oil qi=316.91 bbl/mo · Di=2.051%/yr · Gas qi=843 Mcf/mo · Di=3.55%/yr · EL=136.66 bbl/mo</span>
        <span>Mid-month discounting: PV = Σ CF/(1+r)^((t+0.5)/12) · CAPEX $1M at t=0 · Excel model: SUMPRODUCT formula-driven</span>
      </div>
    </div>
  );
}
