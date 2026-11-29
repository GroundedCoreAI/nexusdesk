import type {ThemeConfig} from 'antd';

/** One management-console theme. Colour values mirror tokens.css --sk-*
 *  (see docs/design/ui-spec.md §1, §5.5). antd tokens need literal colours,
 *  so keep this table in sync with --sk-blue / --sk-ink / --sk-muted / --sk-line. */
export const consoleTheme: ThemeConfig = {
  token: {
    colorPrimary:'#1677ff', colorInfo:'#1677ff', colorLink:'#1677ff',
    colorText:'#17233c', colorTextSecondary:'#7a879d', colorBgLayout:'#ffffff',
    colorBorder:'#e4e9f3', colorBorderSecondary:'#e7ecf6',
    borderRadius:8, controlHeight:36, fontSize:13,
    fontFamily:'Inter, "Microsoft YaHei", "Nirmala UI", "Noto Sans Devanagari", sans-serif',
    boxShadow:'none', boxShadowSecondary:'0 8px 28px rgba(35,40,70,.08)',
  },
  components:{
    // Ant Design computes color variants from literals. Keep these aligned with --sk-button-* in tokens.css.
    Button:{
      borderRadius:8, primaryShadow:'none', dangerShadow:'none', fontWeight:600,
      colorPrimary:'#085fd9', colorPrimaryHover:'#0752bf', colorPrimaryActive:'#06459e',
      defaultColor:'#35445e', defaultBorderColor:'#d8e3f2',
      defaultHoverBg:'#f5f8fe', defaultHoverBorderColor:'#9cbef5', defaultHoverColor:'#085fd9',
      defaultActiveBg:'#eaf3ff', defaultActiveBorderColor:'#085fd9', defaultActiveColor:'#06459e',
      colorLink:'#085fd9', colorLinkHover:'#0752bf', colorLinkActive:'#06459e',
      textHoverBg:'#eaf3ff'
    },
    Card:{borderRadiusLG:12,headerFontSize:15,headerHeight:52,bodyPadding:20},
    Table:{headerBg:'#f1f5fd',headerColor:'#7a879d',rowHoverBg:'#f5f8fe',cellPaddingBlock:16},
    Input:{activeBorderColor:'#e4e9f3',activeShadow:'none'},
    InputNumber:{activeBorderColor:'#e4e9f3',activeShadow:'none'},
    DatePicker:{activeBorderColor:'#e4e9f3',activeShadow:'none'},
    Select:{activeBorderColor:'#e4e9f3',activeOutlineColor:'transparent',optionSelectedBg:'#eaf3ff'},
    Tabs:{inkBarColor:'#1677ff',itemSelectedColor:'#1677ff',horizontalItemGutter:26},
    Modal:{borderRadiusLG:10}, Drawer:{footerPaddingBlock:16,footerPaddingInline:24},
    Pagination:{itemActiveBg:'#eaf3ff'},
  },
};
