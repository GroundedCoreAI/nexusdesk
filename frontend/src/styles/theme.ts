import type {ThemeConfig} from 'antd';

/** One management-console theme. Colour values mirror tokens.css --sk-*
 *  (see docs/design/ui-spec.md §1, §5.5). antd tokens need literal colours,
 *  so keep this table in sync with --sk-blue / --sk-ink / --sk-muted / --sk-line. */
export const consoleTheme: ThemeConfig = {
  token: {
    colorPrimary:'#1677ff', colorInfo:'#1677ff', colorLink:'#1677ff',
    colorText:'#17233c', colorTextSecondary:'#7a879d', colorBgLayout:'#ffffff',
    colorBorder:'#e9eef6', colorBorderSecondary:'#e7ecf6',
    borderRadius:6, controlHeight:36, fontSize:13,
    fontFamily:'Inter, "Microsoft YaHei", "Nirmala UI", "Noto Sans Devanagari", sans-serif',
    boxShadow:'none', boxShadowSecondary:'0 8px 28px rgba(35,40,70,.08)',
  },
  components:{
    Button:{borderRadius:6,primaryShadow:'none',fontWeight:500},
    Card:{borderRadiusLG:8,headerFontSize:15,headerHeight:52,bodyPadding:24},
    Table:{headerBg:'#f1f5fd',headerColor:'#7a879d',rowHoverBg:'#f5f8fe',cellPaddingBlock:16},
    Input:{activeBorderColor:'#1677ff',activeShadow:'0 0 0 2px rgba(22,119,255,.08)'},
    Select:{activeBorderColor:'#1677ff',optionSelectedBg:'#eaf3ff'},
    Tabs:{inkBarColor:'#1677ff',itemSelectedColor:'#1677ff',horizontalItemGutter:26},
    Modal:{borderRadiusLG:10}, Drawer:{footerPaddingBlock:16,footerPaddingInline:24},
    Pagination:{itemActiveBg:'#eaf3ff'},
  },
};
