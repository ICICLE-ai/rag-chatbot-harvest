import { Ionicons } from '@expo/vector-icons';
import * as Clipboard from 'expo-clipboard';
import { useState } from 'react';
import { StyleSheet, View } from 'react-native';
import IconTooltip from './Icontooltip';

type Props = {
  messageText: string;
  onRetry: () => void;
  onEdit: () => void;
};

export default function UserMessageActions({ messageText, onRetry, onEdit }: Props) {
  const [isCopied, setIsCopied] = useState(false);

  const handleCopy = async () => {
    await Clipboard.setStringAsync(messageText);
    setIsCopied(true);
    setTimeout(() => {
      setIsCopied(false);
    }, 1500);
  };

  return (
    <View style={styles.actionsRow}>
      <IconTooltip label="Retry" onPress={onRetry}>
        <Ionicons name="refresh-outline" size={16} color="#999" />
      </IconTooltip>

      <IconTooltip label="Edit" onPress={onEdit}>
        <Ionicons name="pencil-outline" size={16} color="#999" />
      </IconTooltip>

      <IconTooltip label="Copy" onPress={handleCopy}>
        <Ionicons
          name={isCopied ? 'checkmark' : 'copy-outline'}
          size={16}
          color={isCopied ? '#4CAF50' : '#999'}
        />
      </IconTooltip>
    </View>
  );
}

const styles = StyleSheet.create({
  actionsRow: {
    flexDirection: 'row',
    gap: 4,
    position: 'absolute',
    bottom: 0,
    right: 0,
  },
});