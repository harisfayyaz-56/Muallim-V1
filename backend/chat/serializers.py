from rest_framework import serializers
from chat.models import Thread, Message


class MessageSerializer(serializers.ModelSerializer):
    senderId = serializers.IntegerField(source='sender.id')
    senderName = serializers.SerializerMethodField()
    senderAvatar = serializers.SerializerMethodField()
    timestamp = serializers.DateTimeField(source='created_at')
    isRead = serializers.BooleanField(source='is_read')

    class Meta:
        model = Message
        fields = ['id', 'senderId', 'senderName', 'senderAvatar', 'content', 'timestamp', 'isRead']

    def get_senderName(self, obj):
        return obj.sender.get_full_name() or obj.sender.username

    def get_senderAvatar(self, obj):
        profile = getattr(obj.sender, 'profile', None)
        request = self.context.get('request')
        if profile and profile.profile_picture:
            return request.build_absolute_uri(profile.profile_picture.url) if request else profile.profile_picture.url
        return None


class ThreadSerializer(serializers.ModelSerializer):
    participantId = serializers.SerializerMethodField()
    participantTeacherId = serializers.SerializerMethodField()
    participantName = serializers.SerializerMethodField()
    participantAvatar = serializers.SerializerMethodField()
    participantRole = serializers.SerializerMethodField()
    lastMessage = serializers.SerializerMethodField()
    lastMessageTime = serializers.SerializerMethodField()
    unreadCount = serializers.SerializerMethodField()
    messages = serializers.SerializerMethodField()
    totalMessages = serializers.SerializerMethodField()

    class Meta:
        model = Thread
        fields = [
            'id', 'participantId', 'participantTeacherId', 'participantName', 'participantAvatar', 'participantRole',
            'lastMessage', 'lastMessageTime', 'unreadCount', 'messages', 'totalMessages'
        ]

    def get_other_user(self, obj):
        request = self.context.get('request')
        if not request:
            return obj.student
        return obj.teacher if request.user == obj.student else obj.student

    def get_participantId(self, obj):
        other = self.get_other_user(obj)
        return other.id

    def get_participantTeacherId(self, obj):
        other = self.get_other_user(obj)
        if hasattr(other, 'teacher_profile'):
            return other.teacher_profile.id
        return None

    def get_participantName(self, obj):
        other = self.get_other_user(obj)
        return other.get_full_name() or other.username

    def get_participantAvatar(self, obj):
        other = self.get_other_user(obj)
        profile = getattr(other, 'profile', None)
        request = self.context.get('request')
        if profile and profile.profile_picture:
            return request.build_absolute_uri(profile.profile_picture.url) if request else profile.profile_picture.url
        return None

    def get_participantRole(self, obj):
        other = self.get_other_user(obj)
        if other == obj.teacher:
            return 'teacher'
        return 'student'

    def get_lastMessage(self, obj):
        last_msg = obj.messages.order_by('-created_at').first()
        return last_msg.content if last_msg else ""

    def get_lastMessageTime(self, obj):
        last_msg = obj.messages.order_by('-created_at').first()
        time = last_msg.created_at if last_msg else obj.updated_at
        return time.isoformat()

    def get_unreadCount(self, obj):
        request = self.context.get('request')
        if not request:
            return 0
        return obj.messages.filter(recipient=request.user, is_read=False).count()

    def get_messages(self, obj):
        msgs = obj.messages.order_by('-created_at')[:15]
        reversed_msgs = list(msgs)[::-1]
        return MessageSerializer(reversed_msgs, many=True, context=self.context).data

    def get_totalMessages(self, obj):
        return obj.messages.count()
