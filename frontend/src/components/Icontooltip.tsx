import { useState } from 'react';
import { Platform, StyleSheet, Text, TouchableOpacity, View } from 'react-native';

type Props = {
  label: string;
  onPress: () => void;
  children: React.ReactNode;
};

export default function IconTooltip({ label, onPress, children }: Props) {
  const [hovered, setHovered] = useState(false);

  if (Platform.OS !== 'web') {
    return (
      <TouchableOpacity style={styles.iconButton} onPress={onPress}>
        {children}
      </TouchableOpacity>
    );
  }

  return (
    <View
      style={styles.wrapper}
      // @ts-ignore - web only props
      onMouseEnter={() => setHovered(true)}
      onMouseLeave={() => setHovered(false)}
    >
      {hovered && (
        <View style={styles.tooltip} pointerEvents="none">
          <Text style={styles.tooltipText}>{label}</Text>
        </View>
      )}
      <TouchableOpacity style={styles.iconButton} onPress={onPress}>
        {children}
      </TouchableOpacity>
    </View>
  );
}

const styles = StyleSheet.create({
  wrapper: {
    position: 'relative',
    alignItems: 'center',
    justifyContent: 'center',
  },
  iconButton: {
    padding: 6,
    borderRadius: 6,
  },
  tooltip: {
    position: 'absolute',
    bottom: '100%',
    alignSelf: 'center',
    backgroundColor: '#000',
    paddingHorizontal: 10,
    paddingVertical: 6,
    borderRadius: 6,
    marginBottom: 4,
    zIndex: 10,
  },
  tooltipText: {
    color: 'white',
    fontSize: 13,
    fontWeight: '500',
    whiteSpace: 'nowrap',
  } as any,
});