import { useTheme } from '@/context/ThemeContext';
import { Ionicons } from '@expo/vector-icons';
import { useState } from 'react';
import { Modal, Platform, ScrollView, StyleSheet, Text, TextInput, TouchableOpacity, View } from 'react-native';

type SettingsSection = 'general';

const sections: { key: SettingsSection; label: string; icon: keyof typeof Ionicons.glyphMap }[] = [
  { key: 'general', label: 'General', icon: 'settings-outline' },
];

const appearanceOptions: { key: 'system' | 'dark' | 'light'; label: string }[] = [
  { key: 'system', label: 'System' },
  { key: 'dark', label: 'Dark' },
  { key: 'light', label: 'Light' },
];

type Props = {
  visible: boolean;
  onClose: () => void;
};

function GeneralContent() {
  const { mode, setMode, colors } = useTheme();

  return (
    <View style={{ marginTop: 8 }}>
      <View style={[styles.generalRow, { borderBottomColor: colors.border }]}>
        <Text style={{ color: colors.textPrimary, fontSize: 15 }}>Appearance</Text>
        <View style={[styles.segmented, { backgroundColor: colors.surfaceRaised }]}>
          {appearanceOptions.map((opt) => (
            <TouchableOpacity
              key={opt.key}
              style={[
                styles.segment,
                mode === opt.key && { backgroundColor: colors.borderStrong },
              ]}
              onPress={() => setMode(opt.key)}
            >
              <Text
                style={{
                  color: mode === opt.key ? colors.textPrimary : colors.textSecondary,
                  fontSize: 13,
                  fontWeight: mode === opt.key ? '600' : '400',
                }}
              >
                {opt.label}
              </Text>
            </TouchableOpacity>
          ))}
        </View>
      </View>
    </View>
  );
}

export default function SettingsModal({ visible, onClose }: Props) {
  const { colors } = useTheme();
  const [activeSection, setActiveSection] = useState<SettingsSection>('general');
  const [searchText, setSearchText] = useState('');

  const filteredSections = sections.filter((s) =>
    s.label.toLowerCase().includes(searchText.toLowerCase())
  );

  const renderSectionContent = () => {
    if (activeSection === 'general') {
      return <GeneralContent />;
    }
    return <Text style={{ color: colors.textSecondary, fontSize: 14 }}>Content for this section coming soon.</Text>;
  };

  if (Platform.OS !== 'web') {
    return (
      <Modal visible={visible} animationType="slide" onRequestClose={onClose}>
        <View style={[styles.mobileContainer, { backgroundColor: colors.background }]}>
          <View style={styles.mobileHeader}>
            <Text style={{ color: colors.textPrimary, fontSize: 22, fontWeight: '700' }}>Settings</Text>
            <TouchableOpacity onPress={onClose}>
              <Ionicons name="close" size={24} color={colors.textPrimary} />
            </TouchableOpacity>
          </View>

          <ScrollView
            horizontal
            showsHorizontalScrollIndicator={false}
            style={[styles.mobileTabsScroll, { borderBottomColor: colors.border }]}
            contentContainerStyle={styles.mobileTabsContent}
          >
            {sections.map((section) => (
              <TouchableOpacity
                key={section.key}
                style={[
                  styles.mobileTab,
                  { backgroundColor: colors.surfaceRaised },
                  activeSection === section.key && { backgroundColor: colors.borderStrong },
                ]}
                onPress={() => setActiveSection(section.key)}
              >
                <Ionicons
                  name={section.icon}
                  size={16}
                  color={activeSection === section.key ? colors.textPrimary : colors.textSecondary}
                />
                <Text
                  style={{
                    color: activeSection === section.key ? colors.textPrimary : colors.textSecondary,
                    fontSize: 13,
                    fontWeight: activeSection === section.key ? '600' : '400',
                  }}
                >
                  {section.label}
                </Text>
              </TouchableOpacity>
            ))}
          </ScrollView>

          <ScrollView style={styles.mobileContentScroll} contentContainerStyle={styles.mobileContentInner}>
            <Text style={{ color: colors.textPrimary, fontSize: 22, fontWeight: '700', marginBottom: 16 }}>
              {sections.find((s) => s.key === activeSection)?.label}
            </Text>
            {renderSectionContent()}
          </ScrollView>
        </View>
      </Modal>
    );
  }

  return (
    <Modal visible={visible} transparent animationType="fade" onRequestClose={onClose}>
      <View style={styles.overlay}>
        <View style={[styles.modalBox, { backgroundColor: colors.surface }]}>
          <View style={[styles.sidebar, { backgroundColor: colors.background, borderRightColor: colors.border }]}>
            <View style={[styles.searchWrapper, { backgroundColor: colors.surfaceRaised }]}>
              <Ionicons name="search-outline" size={16} color={colors.textSecondary} />
              <TextInput
                style={[styles.searchInput, { color: colors.textPrimary }]}
                placeholder="Search"
                placeholderTextColor={colors.textSecondary}
                value={searchText}
                onChangeText={setSearchText}
              />
            </View>

            <Text style={{ color: colors.textSecondary, fontSize: 12, marginBottom: 8, paddingLeft: 4 }}>Settings</Text>

            <ScrollView style={{ flex: 1 }}>
              {filteredSections.map((section) => (
                <TouchableOpacity
                  key={section.key}
                  style={[
                    styles.sidebarItem,
                    activeSection === section.key && { backgroundColor: colors.surfaceRaised },
                  ]}
                  onPress={() => setActiveSection(section.key)}
                >
                  <Ionicons
                    name={section.icon}
                    size={18}
                    color={activeSection === section.key ? colors.textPrimary : colors.textSecondary}
                  />
                  <Text
                    style={{
                      color: activeSection === section.key ? colors.textPrimary : colors.textSecondary,
                      fontSize: 14,
                      fontWeight: activeSection === section.key ? '600' : '400',
                    }}
                  >
                    {section.label}
                  </Text>
                </TouchableOpacity>
              ))}
            </ScrollView>
          </View>

          <View style={styles.content}>
            <TouchableOpacity style={styles.closeButton} onPress={onClose}>
              <Ionicons name="close" size={22} color={colors.textPrimary} />
            </TouchableOpacity>

            <ScrollView style={styles.contentScroll} contentContainerStyle={styles.contentInner}>
              <Text style={{ color: colors.textPrimary, fontSize: 22, fontWeight: '700', marginBottom: 16 }}>
                {sections.find((s) => s.key === activeSection)?.label}
              </Text>
              {renderSectionContent()}
            </ScrollView>
          </View>
        </View>
      </View>
    </Modal>
  );
}

const styles = StyleSheet.create({
  overlay: {
    flex: 1,
    backgroundColor: 'rgba(0,0,0,0.6)',
    alignItems: 'center',
    justifyContent: 'center',
    padding: 24,
  },
  modalBox: {
    flexDirection: 'row',
    borderRadius: 16,
    width: '100%',
    maxWidth: 900,
    height: '85%',
    maxHeight: 640,
    overflow: 'hidden',
  },
  sidebar: {
    width: 240,
    borderRightWidth: 1,
    padding: 16,
  },
  searchWrapper: {
    flexDirection: 'row',
    alignItems: 'center',
    borderRadius: 8,
    paddingHorizontal: 10,
    paddingVertical: 8,
    gap: 8,
    marginBottom: 16,
  },
  searchInput: {
    flex: 1,
    fontSize: 13,
    outlineStyle: 'none',
  } as any,
  sidebarItem: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
    paddingVertical: 9,
    paddingHorizontal: 10,
    borderRadius: 8,
    marginBottom: 2,
  },
  content: {
    flex: 1,
    padding: 24,
  },
  closeButton: {
    position: 'absolute',
    top: 16,
    right: 16,
    zIndex: 10,
  },
  contentScroll: {
    flex: 1,
  },
  contentInner: {
    paddingTop: 8,
  },
  generalRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingVertical: 16,
    borderBottomWidth: 1,
  },
  segmented: {
    flexDirection: 'row',
    borderRadius: 8,
    padding: 2,
    gap: 2,
  },
  segment: {
    paddingHorizontal: 14,
    paddingVertical: 6,
    borderRadius: 6,
  },
  mobileContainer: {
    flex: 1,
    paddingTop: 50,
  },
  mobileHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    paddingHorizontal: 20,
    paddingBottom: 16,
  },
  mobileTabsScroll: {
    flexGrow: 0,
    borderBottomWidth: 1,
  },
  mobileTabsContent: {
    paddingHorizontal: 16,
    gap: 8,
    paddingBottom: 12,
  },
  mobileTab: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    paddingHorizontal: 14,
    paddingVertical: 8,
    borderRadius: 20,
  },
  mobileContentScroll: {
    flex: 1,
  },
  mobileContentInner: {
    padding: 20,
  },
});