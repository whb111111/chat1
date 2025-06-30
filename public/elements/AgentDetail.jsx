import { Card, CardHeader, CardTitle, CardContent } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { Progress } from "@/components/ui/progress"
import { Avatar, AvatarImage, AvatarFallback } from "@/components/ui/avatar"
import { Button } from "@/components/ui/button"
import { Textarea } from "@/components/ui/textarea"
import { useState } from "react"
import { Clock, User, Tag, ThumbsUp, Share2, MessageCircle, Heart, ChevronDown, ChevronUp, Twitter, Facebook } from "lucide-react"
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogFooter,
  DialogClose,
} from "@/components/ui/dialog"

export default function AgentDetailCard() {
  // 添加选项卡状态管理
  const [activeTab, setActiveTab] = useState("details");  // 添加对话框状态和评论状态
  const [showCommentDialog, setShowCommentDialog] = useState(false);
  const [commentText, setCommentText] = useState("");
  // 添加分享对话框状态
  const [showShareDialog, setShowShareDialog] = useState(false);
  const [shareText, setShareText] = useState("");
  // 添加折叠状态
  const [isExpanded, setIsExpanded] = useState(false);

  const [likesCount, setLikesCount] = useState(props.likes || 50);
  const [sharesCount, setSharesCount] = useState(props.shares || 23);
  const [commentsCount, setCommentsCount] = useState(props.comments || 12);
  const [heartsCount, setHeartsCount] = useState(props.hearts || 18); // 新增红心计数
  const [isFollowing, setIsFollowing] = useState(false);
  
  // 分享功能处理函数
  const handleShare = (platform) => {
    const shareUrl = window.location.href;
    const text = encodeURIComponent(shareText || "分享这个有趣的Agent!");
    
    if (platform === 'twitter') {
      window.open(`https://twitter.com/intent/tweet?text=${text}&url=${shareUrl}`, '_blank');
    } else if (platform === 'facebook') {
      window.open(`https://www.facebook.com/sharer/sharer.php?u=${shareUrl}`, '_blank');
    }
    
    setSharesCount(prev => prev + 1);
    setShowShareDialog(false);
  };
  
  return (
    <Card className="w-full max-w-md">
      <CardHeader className="pb-2">
        <div className="flex justify-between items-center">
          <div className="flex items-center gap-3">
            <Avatar className="h-8 w-8">
              <AvatarImage src="https://chat.zen7.com/avatars/zen7" alt={props.name} />
              <AvatarFallback>{props.name?.charAt(0) || "A"}</AvatarFallback>
            </Avatar>
            <div className="flex items-center gap-2">
              <CardTitle className="text-base font-medium">
                {props.name || 'Unnamed Agent'}
              </CardTitle>
              <Button
                variant="outline"
                size="sm"
                className="h-6 px-2 text-xs"
                onClick={() => setIsFollowing(prev => !prev)}
              >
                {isFollowing ? "已关注" : "关注"}
              </Button>
            </div>
          </div>
          <div className="flex items-center gap-3">
            {/* 互动图标和数量 */}
            <div className="flex flex-col items-center">
              <button className="p-1 rounded-full hover:bg-gray-100" onClick={() => setLikesCount(prev => prev + 1)}>
                <ThumbsUp className="h-4 w-4 text-gray-600" />
              </button>
              <span className="text-xs text-gray-500">{likesCount}</span>
            </div>
            <div className="flex flex-col items-center">
              <button className="p-1 rounded-full hover:bg-gray-100" onClick={() => setHeartsCount(prev => prev + 1)}>
                <Heart className="h-4 w-4 text-red-500" /> {/* 红心图标，使用红色 */}
              </button>
              <span className="text-xs text-gray-500">{heartsCount}</span>
            </div>
            <div className="flex flex-col items-center">
              <button className="p-1 rounded-full hover:bg-gray-100" onClick={() => setShowShareDialog(true)}>
                <Share2 className="h-4 w-4 text-gray-600" />
              </button>
              <span className="text-xs text-gray-500">{sharesCount}</span>
            </div>
            <div className="flex flex-col items-center">
              <button className="p-1 rounded-full hover:bg-gray-100" onClick={() => setActiveTab("comments")}>
                <MessageCircle className="h-4 w-4 text-gray-600" />
              </button>
              <span className="text-xs text-gray-500">{commentsCount}</span>
            </div>            
            <Badge variant="outline"  >
              {props.status || 'Unknown'}
            </Badge>
            
            <button 
              className="ml-2 p-1 rounded-full hover:bg-gray-100 focus:outline-none"
              onClick={() => setIsExpanded(prev => !prev)}
              aria-label={isExpanded ? "收起内容" : "展开内容"}
            >
              {isExpanded ? (
                <ChevronUp className="h-4 w-4 text-gray-500" />
              ) : (
                <ChevronDown className="h-4 w-4 text-gray-500" />
              )}
            </button>
          </div>
        </div>      </CardHeader>
      {isExpanded && (
        <CardContent>
          <div className="space-y-4">
            {/* 自定义选项卡实现 */}
            <div className="mt-4">
            {/* 选项卡标题 */}
            <div className="flex border-b">
              <TabButton 
                isActive={activeTab === "details"} 
                onClick={() => setActiveTab("details")}
              >
                OverView
              </TabButton>
              <TabButton 
                isActive={activeTab === "config"} 
                onClick={() => setActiveTab("config")}
              >
                Config
              </TabButton>
              <TabButton 
                isActive={activeTab === "comments"} 
                onClick={() => setActiveTab("comments")}
              >
                Comments
              </TabButton>
            </div>
            
            {/* 选项卡内容 */}
            <div className="pt-4">
              {activeTab === "details" && (
                <div className="grid grid-cols-2 gap-4 text-sm">
                  <div className="flex items-center gap-2">
                    <User className="h-4 w-4 opacity-70" />
                    <span>{props.address || ''}</span>
                  </div>
                  <div className="flex items-center gap-2">
                    <Clock className="h-4 w-4 opacity-70" />
                    <span>{props.owner_address || ''}</span>
                  </div>
                  <div className="flex items-center gap-2 col-span-2">
                    <Tag className="h-4 w-4 opacity-70" />
                    <span>{props.tools || ''}</span>
                  </div> 
                  <h4 className="text-sm font-medium"></h4>
                  <p className="text-sm text-muted-foreground">
                    {props.config || ''}
                  </p>
                </div>
              )}
              {activeTab === "config" && (
                <div className="space-y-4">
                  <Textarea
                    placeholder="config..."
                    className="w-full"
                    rows={2}
                    value={props.config}
                    onChange={(e) => setCommentText(e.target.value)}
                  />
                  <Button size="sm" onClick={() => setShowCommentDialog(true)}>Copy</Button>
                </div>
              )}
              {activeTab === "comments" && (
                <div className="space-y-4">
                  <div className="space-y-2">
                    <h4 className="text-sm font-medium">评论 (0)</h4>
                    <div className="text-sm text-muted-foreground">暂无评论</div>
                  </div>
                  <Textarea
                    placeholder="添加评论..."
                    className="w-full"
                    rows={2}
                    value={commentText}
                    onChange={(e) => setCommentText(e.target.value)}
                  />
                  <Button size="sm" onClick={() => setShowCommentDialog(true)}>发表评论</Button>
                  
                  {/* 发表评论对话框 */}
                  <Dialog open={showCommentDialog} onOpenChange={setShowCommentDialog}>
                    <DialogContent className="sm:max-w-md">
                      <DialogHeader>
                        <DialogTitle>确认发表评论</DialogTitle>
                      </DialogHeader>
                      <div className="py-4">
                        <p className="text-sm text-muted-foreground mb-2">您确定要发表以下评论吗？</p>
                        <div className="bg-secondary p-3 rounded-md text-sm">
                          {commentText || "评论内容为空"}
                        </div>
                      </div>
                      <DialogFooter className="sm:justify-between">
                        <DialogClose asChild>
                          <Button type="button" variant="secondary">
                            取消
                          </Button>
                        </DialogClose>
                        <Button 
                          type="button"
                          onClick={() => {
                            // 这里可以添加提交评论的逻辑
                            alert("评论已提交：" + commentText);
                            setCommentText("");
                            setShowCommentDialog(false);
                          }}
                        >
                          确认发表
                        </Button>
                      </DialogFooter>
                    </DialogContent>                  </Dialog>
                </div>
              )}            </div>
          </div>
          
        </div>
      </CardContent>
      )}
      
      {/* 分享对话框 */}
      <Dialog open={showShareDialog} onOpenChange={setShowShareDialog}>
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle>分享到社交媒体</DialogTitle>
          </DialogHeader>
          <div className="py-4">
            <Textarea 
              value={shareText} 
              onChange={(e) => setShareText(e.target.value)}
              className="mb-4"
              placeholder="写点什么..."
            />
            <div className="flex justify-center gap-4">
              <Button onClick={() => handleShare('twitter')} className="flex items-center gap-2 bg-[#1DA1F2] hover:bg-[#1a94e0]">
                <Twitter className="h-4 w-4" />
                Twitter
              </Button>
              <Button onClick={() => handleShare('facebook')} className="flex items-center gap-2 bg-[#4267B2] hover:bg-[#3b5998]">
                <Facebook className="h-4 w-4" />
                Facebook
              </Button>
            </div>
          </div>
          <DialogFooter>
            <DialogClose asChild>
              <Button type="button" variant="secondary">
                取消
              </Button>
            </DialogClose>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </Card>
  )
}

// 选项卡按钮组件
function TabButton({ isActive, onClick, children }) {
  return (
    <button 
      className={`px-4 py-2 ${isActive ? "border-b-2 border-primary font-medium" : "text-muted-foreground"}`}
      onClick={onClick}
    >
      {children}
    </button>
  );
}